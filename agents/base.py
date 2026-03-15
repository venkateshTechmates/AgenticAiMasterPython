"""
Base agent class.

Every specialist agent inherits from BaseAgent and only needs to:
1. Define `AGENT_NAME`, `SYSTEM_PROMPT`, and `AGENT_SCOPE`
2. Override `_call_tools(query, context)` if it needs tool execution
3. Optionally override `_build_user_prompt(query, rag_result, context)`

The base class handles:
- RAG pipeline invocation
- Claude LLM completion
- Structured AgentResponse construction
- Latency tracking
"""
from __future__ import annotations

import time
from typing import Any, Callable, Coroutine, Dict, List, Optional

from core.llm import complete, get_model
from core.models import AgentName, AgentRequest, AgentResponse, AgentStatus
from rag.pipeline import RAGResult, run_rag_pipeline

# Type alias for the optional async event callback
EventCallback = Optional[Callable[[str, Dict[str, Any]], Coroutine]]


class BaseAgent:
    AGENT_NAME: AgentName = AgentName.ORCHESTRATOR
    AGENT_SCOPE: str = ""           # filter passed to the RAG retriever
    SYSTEM_PROMPT: str = (
        "You are a helpful ecommerce AI assistant. "
        "Use only the provided context to answer the question. "
        "Be concise, accurate, and cite your sources using [N] notation."
    )
    RAG_TOP_K: int = 20
    RAG_TOP_N: int = 5

    # ── main entry ────────────────────────────────────────────────────────────

    async def run(self, request: AgentRequest, on_event: EventCallback = None) -> AgentResponse:
        """
        Run the full agent pipeline: tools → RAG → LLM.

        on_event: optional async callback(event_name, data_dict) called at each
                  sub-step so the streaming endpoint can emit granular SSE events.
        """
        t0 = time.perf_counter()

        async def _emit(event_name: str, data: Dict[str, Any]) -> None:
            if on_event:
                await on_event(event_name, {"agent": self.AGENT_NAME.value, **data})

        try:
            # 0. Planning phase — signal intent understood, tools being prepared
            await _emit("planning_start", {"scope": self.AGENT_SCOPE})

            # 1. Optional tool calls (subclasses override this)
            tool_results = await self._call_tools(request.query, request.context)

            await _emit("planning_done", {"tools": list((tool_results or {}).keys())})

            # 2. RAG retrieval
            await _emit("rag_start", {"scope": self.AGENT_SCOPE, "top_k": self.RAG_TOP_K})
            rag_result = await run_rag_pipeline(
                query=request.query,
                agent_scope=self.AGENT_SCOPE,
                top_k=self.RAG_TOP_K,
                top_n=self.RAG_TOP_N,
            )
            await _emit("rag_done", {
                "chunks": len(rag_result.documents),
                "scope": self.AGENT_SCOPE,
            })

            # 3. Build prompt
            user_prompt = self._build_user_prompt(request.query, rag_result, request.context, tool_results)

            # 4. LLM completion
            await _emit("llm_start", {"model": get_model("agent")})
            answer = await complete(
                system=self.SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
                model=get_model("agent"),
                max_tokens=1024,
            )
            await _emit("llm_done", {})

            latency = (time.perf_counter() - t0) * 1000
            return AgentResponse(
                message_id=request.message_id,
                agent=self.AGENT_NAME,
                status=AgentStatus.SUCCESS,
                confidence=0.9,
                answer=answer,
                retrieved_chunks=[d.chunk_id for d in rag_result.documents],
                tool_calls=[str(k) for k in (tool_results or {}).keys()],
                reasoning_trace=f"Retrieved {len(rag_result.documents)} chunks via {self.AGENT_SCOPE} scope",
                latency_ms=round(latency, 2),
            )
        except Exception as exc:  # pylint: disable=broad-except
            latency = (time.perf_counter() - t0) * 1000
            return AgentResponse(
                message_id=request.message_id,
                agent=self.AGENT_NAME,
                status=AgentStatus.FAILED,
                confidence=0.0,
                answer="",
                error=str(exc),
                latency_ms=round(latency, 2),
            )

    # ── override points ───────────────────────────────────────────────────────

    async def _call_tools(
        self,
        query: str,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Override in subclasses to execute domain-specific tools."""
        return {}

    def _build_user_prompt(
        self,
        query: str,
        rag_result: RAGResult,
        context: Dict[str, Any],
        tool_results: Dict[str, Any],
    ) -> str:
        """Build the user turn of the LLM prompt."""
        parts = [f"User query: {query}\n"]

        if rag_result.context_str and "No relevant context" not in rag_result.context_str:
            parts.append(f"Retrieved context:\n{rag_result.context_str}\n")

        if tool_results:
            import json
            parts.append(f"Tool results:\n{json.dumps(tool_results, indent=2)}\n")

        if context:
            relevant_ctx = {
                k: v for k, v in context.items()
                if k in {"user_id", "location", "prior_purchases", "page_context"}
            }
            if relevant_ctx:
                parts.append(f"User context: {relevant_ctx}\n")

        parts.append(
            "Based on the above context and tool results, provide a helpful, accurate answer. "
            "Cite retrieved sources using [N] notation where applicable."
        )
        return "\n".join(parts)
