"""
Orchestrator Agent — master coordinator.

Responsibilities:
1. Classify user intent(s) with confidence scores
2. Select and invoke specialist agents (sequential or parallel)
3. Run the Fraud Agent silently on all transactions
4. Synthesize multi-agent responses into a single coherent reply
5. Handle agent failures gracefully
6. Manage escalation to human agents
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

from core.llm import complete, complete_json, get_model
from core.models import (
    AgentName,
    AgentRequest,
    AgentResponse,
    AgentStatus,
    GraphState,
    IntentClassification,
    RoutingDecision,
    RoutingPlan,
)

logger = logging.getLogger(__name__)

# Intent → AgentName mapping
_INTENT_AGENT_MAP: Dict[str, AgentName] = {
    "product_search": AgentName.SEARCH,
    "product_comparison": AgentName.CATALOG,
    "product_detail_question": AgentName.CATALOG,
    "availability_check": AgentName.CATALOG,
    "add_to_cart": AgentName.SEARCH,
    "checkout_help": AgentName.SUPPORT,
    "payment_issue": AgentName.SUPPORT,
    "coupon_validation": AgentName.PRICING,
    "order_tracking": AgentName.ORDER,
    "order_modification": AgentName.ORDER,
    "return_initiation": AgentName.ORDER,
    "refund_status": AgentName.ORDER,
    "personalized_rec": AgentName.RECOMMENDATION,
    "complementary_item": AgentName.RECOMMENDATION,
    "trending_products": AgentName.RECOMMENDATION,
    "account_access": AgentName.SUPPORT,
    "profile_update": AgentName.SUPPORT,
    "preference_settings": AgentName.SUPPORT,
    "return_policy": AgentName.SUPPORT,
    "shipping_policy": AgentName.SUPPORT,
    "warranty_inquiry": AgentName.CATALOG,
    "price_inquiry": AgentName.PRICING,
    "price_history": AgentName.PRICING,
    "sales_report": AgentName.ANALYTICS,
    "inventory_status": AgentName.ANALYTICS,
    "conversion_analysis": AgentName.ANALYTICS,
    "general_support": AgentName.SUPPORT,
}

_CLASSIFICATION_SYSTEM = """\
You are an intent classification engine for an ecommerce AI assistant.
Classify the user's message into one or more intents from this taxonomy:

product_search, product_comparison, product_detail_question, availability_check,
add_to_cart, checkout_help, payment_issue, coupon_validation,
order_tracking, order_modification, return_initiation, refund_status,
personalized_rec, complementary_item, trending_products,
account_access, profile_update, preference_settings,
return_policy, shipping_policy, warranty_inquiry,
price_inquiry, price_history,
sales_report, inventory_status, conversion_analysis, general_support

Return ONLY a JSON object with this structure:
{
  "intents": [
    {"intent": "<intent_name>", "confidence": <0.0-1.0>, "slots": {<slot_name>: <value>}}
  ],
  "routing_plan": "parallel" | "sequential",
  "context_keys": ["user_id", "recent_orders", ...]
}
Rules:
- Include multiple intents only if the user is genuinely asking about multiple distinct things.
- Use "parallel" routing when intents are independent; "sequential" when one depends on the other.
- Extract relevant slots (category, price, brand, order_id, sku, etc.) when present.
- Minimum confidence threshold: 0.6. Omit intents below that.
"""

_SYNTHESIS_SYSTEM = """\
You are a senior customer experience specialist synthesizing answers from multiple AI agents.
Combine the agent responses into a single, coherent, helpful reply.
Rules:
- Do not repeat the user's question.
- Integrate all agent answers smoothly — avoid "Agent 1 says... Agent 2 says...".
- Preserve factual accuracy and citations ([N]).
- If an agent failed or had low confidence, note that information may be limited.
- Keep the tone warm, professional, and concise.
- Use markdown formatting (bullet lists, bold) where it improves readability.
"""


class OrchestratorAgent:
    """Central coordinator that drives the full multi-agent pipeline."""

    # ── Intent classification ─────────────────────────────────────────────────

    async def classify_intent(self, state: GraphState) -> GraphState:
        """Parse user message into structured intent(s) and routing plan."""
        history_ctx = ""
        if state.chat_history:
            last_turns = state.chat_history[-4:]
            history_ctx = "\n".join(
                f"{m.role.upper()}: {m.content}" for m in last_turns
            )

        messages = [
            {
                "role": "user",
                "content": (
                    f"Conversation history:\n{history_ctx}\n\n"
                    if history_ctx else ""
                )
                + f"Current user message: {state.user_message}",
            }
        ]

        try:
            raw = await complete_json(
                system=_CLASSIFICATION_SYSTEM,
                messages=messages,
                model=get_model("orchestrator"),
            )
            # Strip markdown code fences if the LLM wrapped its JSON
            cleaned = raw.strip()
            cleaned = re.sub(r'^```(?:json)?\s*', '', cleaned)
            cleaned = re.sub(r'\s*```$', '', cleaned)
            data = json.loads(cleaned)
            logger.info("Intent classification result: %s", json.dumps(data, default=str))
        except Exception as exc:
            logger.warning("Intent classification failed (%s), using fallback. Raw: %s", exc, raw if 'raw' in dir() else 'N/A')
            # Fallback: treat as general support query
            data = {
                "intents": [
                    {"intent": "general_support", "confidence": 0.8, "slots": {}}
                ],
                "routing_plan": "sequential",
                "context_keys": [],
            }

        intents: List[IntentClassification] = []
        for item in data.get("intents", []):
            agent = _INTENT_AGENT_MAP.get(item["intent"], AgentName.SUPPORT)
            intents.append(
                IntentClassification(
                    intent=item["intent"],
                    confidence=item.get("confidence", 0.8),
                    agent=agent,
                    slots=item.get("slots", {}),
                )
            )

        routing_plan = (
            RoutingPlan.PARALLEL
            if data.get("routing_plan") == "parallel"
            else RoutingPlan.SEQUENTIAL
        )

        # Deduplicate agents (same agent may appear for multiple intents)
        seen_agents: set = set()
        primary_agents: List[AgentName] = []
        for intent in intents:
            if intent.agent not in seen_agents:
                seen_agents.add(intent.agent)
                primary_agents.append(intent.agent)

        state.routing_decision = RoutingDecision(
            classified_intents=intents,
            routing_plan=routing_plan,
            primary_agents=primary_agents,
            context_keys=data.get("context_keys", []),
        )
        return state

    # ── Agent invocation ──────────────────────────────────────────────────────

    async def invoke_agents(self, state: GraphState) -> GraphState:
        """Invoke all required specialist agents (parallel or sequential)."""
        if not state.routing_decision:
            state.error = "No routing decision available"
            return state

        from agents import get_agent

        routing = state.routing_decision
        # Build context for agent requests
        last_meta: Dict[str, Any] = state.chat_history[-1].metadata if state.chat_history else {}
        context: Dict[str, Any] = {
            **last_meta,
            "user_id": state.user_id or "anonymous",
            "page_context": state.page_context,
        }

        async def _run_agent(agent_name: AgentName) -> AgentResponse:
            agent = get_agent(agent_name)
            if agent is None:
                return AgentResponse(
                    message_id=state.message_id,
                    agent=agent_name,
                    status=AgentStatus.FAILED,
                    error=f"Agent {agent_name} not found in registry",
                )
            request = AgentRequest(
                message_id=state.message_id,
                session_id=state.session_id,
                to_agent=agent_name,
                query=state.user_message,
                context=context,
                constraints={"timeout_ms": 5000},
            )
            return await agent.run(request)

        # Always run fraud agent silently (fire-and-forget style but we await it)
        fraud_task = asyncio.create_task(_run_agent(AgentName.FRAUD))

        if routing.routing_plan == RoutingPlan.PARALLEL:
            tasks = [_run_agent(agent) for agent in routing.primary_agents]
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            for agent_name, resp in zip(routing.primary_agents, responses):
                if isinstance(resp, Exception):
                    state.agent_responses[agent_name.value] = AgentResponse(
                        message_id=state.message_id,
                        agent=agent_name,
                        status=AgentStatus.FAILED,
                        error=str(resp),
                    )
                else:
                    state.agent_responses[agent_name.value] = resp
        else:
            # Sequential: one agent at a time
            for agent_name in routing.primary_agents:
                resp = await _run_agent(agent_name)
                state.agent_responses[agent_name.value] = resp

        # Collect fraud result
        state.fraud_result = await fraud_task
        return state

    # ── Response synthesis ────────────────────────────────────────────────────

    async def synthesize(self, state: GraphState) -> GraphState:
        """Merge all agent responses into a single user-facing reply."""
        successful_responses = [
            resp
            for resp in state.agent_responses.values()
            if resp.status == AgentStatus.SUCCESS and resp.answer
        ]

        if not successful_responses:
            state.final_answer = (
                "I'm sorry, I wasn't able to retrieve the information you need right now. "
                "Please try again or contact our support team."
            )
            return state

        if len(successful_responses) == 1:
            # Single agent — no synthesis needed
            state.final_answer = successful_responses[0].answer
            state.sources = successful_responses[0].retrieved_chunks
            return state

        # Multi-agent synthesis
        agent_outputs = "\n\n".join(
            f"--- {r.agent.value.upper()} ---\n{r.answer}"
            for r in successful_responses
        )

        messages = [
            {
                "role": "user",
                "content": (
                    f"User message: {state.user_message}\n\n"
                    f"Agent responses to synthesize:\n{agent_outputs}"
                ),
            }
        ]

        try:
            state.final_answer = await complete(
                system=_SYNTHESIS_SYSTEM,
                messages=messages,
                model=get_model("orchestrator"),
                max_tokens=2048,
            )
        except Exception as exc:
            # Fallback: concatenate answers
            state.final_answer = "\n\n".join(r.answer for r in successful_responses)

        # Collect all sources
        state.sources = list(
            {chunk for r in successful_responses for chunk in r.retrieved_chunks}
        )
        return state
