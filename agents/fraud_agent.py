"""
Fraud Detection Agent — operates in shadow mode by default.

This agent runs silently on every transaction and does NOT produce
user-facing responses directly. The orchestrator reads its output to
decide whether to allow, step-up-authenticate, or block an order.
"""
from __future__ import annotations

import json
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName, AgentRequest, AgentResponse, AgentStatus
from config.settings import settings
from tools.fraud_tools import (
    block_account_flag,
    flag_order_for_review,
    get_fraud_history,
    score_transaction_risk,
)
import time


class FraudAgent(BaseAgent):
    AGENT_NAME = AgentName.FRAUD
    AGENT_SCOPE = "fraud_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 3
    SYSTEM_PROMPT = (
        "You are a fraud detection analyst. "
        "Evaluate transaction risk signals and provide a structured risk assessment. "
        "Your output is used internally — never expose raw risk scores to customers. "
        "Explain risk factors concisely for the operations team."
    )

    @property
    def shadow_mode(self) -> bool:
        return settings.fraud_agent_shadow_mode

    async def run(self, request: AgentRequest, on_event=None) -> AgentResponse:
        """Override to add fraud-specific logic with shadow mode support."""
        t0 = time.perf_counter()
        try:
            tool_results = await self._call_tools(request.query, request.context)
            risk_score = tool_results.get("risk_assessment", {}).get("risk_score", 0.0)
            risk_level = tool_results.get("risk_assessment", {}).get("risk_level", "low")

            summary = (
                f"[FRAUD ANALYSIS] Order risk: {risk_level.upper()} (score={risk_score:.2f}). "
                f"Shadow mode: {self.shadow_mode}. "
                f"Signals: {tool_results.get('risk_assessment', {}).get('signals', [])}"
            )

            latency = (time.perf_counter() - t0) * 1000
            return AgentResponse(
                message_id=request.message_id,
                agent=self.AGENT_NAME,
                status=AgentStatus.SUCCESS,
                confidence=1 - risk_score,
                answer=summary,
                tool_calls=list(tool_results.keys()),
                reasoning_trace=json.dumps(tool_results, indent=2),
                latency_ms=round(latency, 2),
            )
        except Exception as exc:
            latency = (time.perf_counter() - t0) * 1000
            return AgentResponse(
                message_id=request.message_id,
                agent=self.AGENT_NAME,
                status=AgentStatus.FAILED,
                error=str(exc),
                latency_ms=round(latency, 2),
            )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        user_id = context.get("user_id", "anonymous")
        order_id = context.get("order_id", "unknown")
        amount = float(context.get("order_total", 0))
        payment_method = context.get("payment_method", "card")

        risk = score_transaction_risk(
            order_id=order_id,
            user_id=user_id,
            amount=amount,
            payment_method=payment_method,
        )
        history = get_fraud_history(user_id)

        results: Dict[str, Any] = {
            "risk_assessment": risk,
            "account_history": history,
        }

        # In active mode, flag high-risk orders
        if not self.shadow_mode and risk["risk_level"] == "high":
            results["flag_result"] = flag_order_for_review(
                order_id, reason=", ".join(risk.get("signals", [])), risk_score=risk["risk_score"]
            )

        return results
