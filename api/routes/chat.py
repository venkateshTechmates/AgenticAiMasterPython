"""
Chat endpoint — streaming SSE + standard JSON response.

POST /v1/chat
"""
from __future__ import annotations

import asyncio
import json
import time
from typing import AsyncIterator

from fastapi import APIRouter, HTTPException
from sse_starlette.sse import EventSourceResponse

from core.models import (
    AgentName,
    AgentRequest,
    AgentResponse,
    AgentStatus,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    GraphState,
    RoutingPlan,
)
from core.session import session_store
from graph.workflow import run_graph

router = APIRouter(prefix="/v1", tags=["Chat"])


# ── Non-streaming ─────────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """
    Standard (non-streaming) chat endpoint.
    Runs the full multi-agent pipeline and returns the final answer.
    """
    t0 = time.perf_counter()

    # Resolve or create session
    session_id = request.session_id
    if not session_id or not await session_store.session_exists(session_id):
        session_id = await session_store.create_session(user_id=request.user_id)

    # Persist user message
    user_msg = ChatMessage(role="user", content=request.message, metadata=request.context)
    await session_store.add_message(session_id, user_msg)

    # Build initial graph state
    history = await session_store.get_history(session_id, max_turns=20)
    initial_state = GraphState(
        session_id=session_id,
        user_message=request.message,
        user_id=request.user_id,
        page_context=request.context.get("page_context", ""),
        chat_history=history,
        message_id=f"msg_{int(time.time() * 1000)}",
    )

    # Run pipeline
    result = await run_graph(initial_state)

    # Persist assistant message
    assistant_msg = ChatMessage(
        role="assistant",
        content=result.final_answer,
        metadata={
            "agents_invoked": list(result.agent_responses.keys()),
            "sources": result.sources,
        },
    )
    await session_store.add_message(session_id, assistant_msg)

    latency = (time.perf_counter() - t0) * 1000
    return ChatResponse(
        session_id=session_id,
        message_id=result.message_id,
        answer=result.final_answer,
        agents_invoked=list(result.agent_responses.keys()),
        sources=result.sources,
        routing_plan=result.routing_decision.routing_plan.value
        if result.routing_decision
        else "",
        latency_ms=round(latency, 2),
    )


# ── Streaming (SSE) ───────────────────────────────────────────────────────────

@router.post("/chat/stream")
async def chat_stream(request: ChatRequest):
    """
    Server-Sent Events streaming chat.

    Emits **granular** events tied to real execution stages:
      start           → session created
      classify_start  → intent classification begins
      classify_done   → classification result + routing decision
      agent_start     → per-agent: about to run
      agent_done      → per-agent: finished (success / fail)
      synthesize_start→ merging agent responses
      token           → incremental word from final answer
      sources         → retrieved chunks
      done            → latency + metadata
      error           → on failure
    """

    async def _event_generator() -> AsyncIterator[dict]:
        t0 = time.perf_counter()

        try:
            from agents import get_agent
            from agents.orchestrator import OrchestratorAgent

            orchestrator = OrchestratorAgent()

            # ── Session ───────────────────────────────────────────────────
            session_id = request.session_id
            if not session_id or not await session_store.session_exists(session_id):
                session_id = await session_store.create_session(user_id=request.user_id)

            user_msg = ChatMessage(role="user", content=request.message, metadata=request.context)
            await session_store.add_message(session_id, user_msg)
            history = await session_store.get_history(session_id, max_turns=20)

            state = GraphState(
                session_id=session_id,
                user_message=request.message,
                user_id=request.user_id,
                page_context=request.context.get("page_context", ""),
                chat_history=history,
                message_id=f"msg_{int(time.time() * 1000)}",
            )

            yield {"event": "start", "data": json.dumps({"session_id": session_id})}

            # ── 1. Classify Intent ────────────────────────────────────────
            yield {"event": "classify_start", "data": json.dumps({})}
            state = await orchestrator.classify_intent(state)

            routing = state.routing_decision
            primary_agents = [a.value for a in routing.primary_agents] if routing else []
            routing_plan = routing.routing_plan.value if routing else "sequential"
            classified_intents = [
                {"intent": ic.intent, "confidence": ic.confidence, "agent": ic.agent.value}
                for ic in (routing.classified_intents if routing else [])
            ]

            yield {
                "event": "classify_done",
                "data": json.dumps({
                    "agents": primary_agents,
                    "routing_plan": routing_plan,
                    "intents": classified_intents,
                }),
            }

            # Also send legacy agent_routing for backward compat
            yield {
                "event": "agent_routing",
                "data": json.dumps({"agents": primary_agents, "routing_plan": routing_plan}),
            }

            # ── 2. Invoke Agents ──────────────────────────────────────────
            if routing:
                last_meta = state.chat_history[-1].metadata if state.chat_history else {}
                context = {
                    **last_meta,
                    "user_id": state.user_id or "anonymous",
                    "page_context": state.page_context,
                }

                async def _run_one(agent_name: AgentName) -> tuple:
                    """Run a single agent, collecting sub-step events for SSE emission."""
                    agent = get_agent(agent_name)
                    sub_events: list = []

                    if agent is None:
                        return AgentResponse(
                            message_id=state.message_id,
                            agent=agent_name,
                            status=AgentStatus.FAILED,
                            error=f"Agent {agent_name} not registered",
                        ), sub_events

                    async def on_event(event_type: str, data: dict) -> None:
                        sub_events.append({
                            "event": event_type,
                            "data": json.dumps(data),
                        })

                    req = AgentRequest(
                        message_id=state.message_id,
                        session_id=state.session_id,
                        to_agent=agent_name,
                        query=state.user_message,
                        context=context,
                        constraints={"timeout_ms": 5000},
                    )
                    resp = await agent.run(req, on_event=on_event)
                    return resp, sub_events

                # Fire fraud agent silently in background (no sub-events exposed)
                yield {"event": "agent_start", "data": json.dumps({"agent": "fraud_agent"})}
                async def _run_fraud():
                    resp, _ = await _run_one(AgentName.FRAUD)
                    return resp
                fraud_task = asyncio.create_task(_run_fraud())

                if routing.routing_plan == RoutingPlan.PARALLEL:
                    # Emit agent_start for all, then gather in parallel
                    for a in routing.primary_agents:
                        yield {"event": "agent_start", "data": json.dumps({"agent": a.value})}

                    tasks = {a: asyncio.create_task(_run_one(a)) for a in routing.primary_agents}

                    for a, task in tasks.items():
                        try:
                            resp, sub_events = await task
                        except Exception as exc:
                            resp = AgentResponse(
                                message_id=state.message_id,
                                agent=a,
                                status=AgentStatus.FAILED,
                                error=str(exc),
                            )
                            sub_events = []
                        # Emit sub-step events (planning → rag → llm) before agent_done
                        for ev in sub_events:
                            yield ev
                        state.agent_responses[a.value] = resp
                        yield {
                            "event": "agent_done",
                            "data": json.dumps({
                                "agent": a.value,
                                "status": resp.status.value,
                            }),
                        }
                else:
                    for a in routing.primary_agents:
                        yield {"event": "agent_start", "data": json.dumps({"agent": a.value})}
                        resp, sub_events = await _run_one(a)
                        # Emit sub-step events (planning → rag → llm) before agent_done
                        for ev in sub_events:
                            yield ev
                        state.agent_responses[a.value] = resp
                        yield {
                            "event": "agent_done",
                            "data": json.dumps({
                                "agent": a.value,
                                "status": resp.status.value,
                            }),
                        }

                # Collect fraud
                state.fraud_result = await fraud_task
                yield {
                    "event": "agent_done",
                    "data": json.dumps({
                        "agent": "fraud_agent",
                        "status": state.fraud_result.status.value if state.fraud_result else "failed",
                    }),
                }

            # ── 3. Synthesize ─────────────────────────────────────────────
            yield {"event": "synthesize_start", "data": json.dumps({})}
            state = await orchestrator.synthesize(state)

            # Stream the answer word by word
            words = (state.final_answer or "").split(" ")
            for i, word in enumerate(words):
                token = word + (" " if i < len(words) - 1 else "")
                yield {"event": "token", "data": json.dumps({"text": token})}

            yield {"event": "synthesize_done", "data": json.dumps({})}

            # Sources
            if state.sources:
                yield {
                    "event": "sources",
                    "data": json.dumps({"chunks": state.sources[:10]}),
                }

            # Persist assistant message
            assistant_msg = ChatMessage(
                role="assistant",
                content=state.final_answer,
                metadata={"agents_invoked": list(state.agent_responses.keys())},
            )
            await session_store.add_message(session_id, assistant_msg)

            latency = (time.perf_counter() - t0) * 1000
            yield {
                "event": "done",
                "data": json.dumps({
                    "session_id": session_id,
                    "message_id": state.message_id,
                    "latency_ms": round(latency, 2),
                }),
            }

        except Exception as exc:
            yield {"event": "error", "data": json.dumps({"error": str(exc)})}

    return EventSourceResponse(_event_generator())
