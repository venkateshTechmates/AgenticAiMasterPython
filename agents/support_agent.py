"""Customer Support Agent — policy Q&A, ticket management, complaint handling."""
from __future__ import annotations

import json
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName
from tools.support_tools import (
    create_support_ticket,
    escalate_to_human,
    get_ticket_status,
    reset_account_flag,
    send_notification,
)


class SupportAgent(BaseAgent):
    AGENT_NAME = AgentName.SUPPORT
    AGENT_SCOPE = "support_agent"
    RAG_TOP_K = 15
    RAG_TOP_N = 5
    SYSTEM_PROMPT = (
        "You are a compassionate, knowledgeable customer support specialist. "
        "Answer policy questions (returns, shipping, warranties, payments) accurately using "
        "the provided knowledge base. Detect negative sentiment and respond with empathy. "
        "Always offer actionable next steps. Cite policy sources with [N]. "
        "If the issue cannot be resolved, create a support ticket and provide the ticket ID. "
        "Only escalate to a human agent if the issue is complex, emotionally charged, "
        "or involves financial disputes."
    )

    # Sentiment detection keywords
    _NEGATIVE_SIGNALS = {
        "frustrated", "angry", "upset", "terrible", "awful", "broken", "damaged",
        "never again", "worst", "horrible", "scam", "fraud", "stolen",
    }

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        user_id = context.get("user_id", "anonymous")
        q_lower = query.lower()

        # Detect negative sentiment
        has_negative = any(kw in q_lower for kw in self._NEGATIVE_SIGNALS)
        results["sentiment"] = "negative" if has_negative else "neutral"

        # Ticket lookup
        ticket_match = None
        import re
        ticket_m = re.search(r"TKT-[A-Z0-9]+", query)
        if ticket_m:
            results["ticket_status"] = get_ticket_status(ticket_m.group(0))

        # Account issue detection
        if any(w in q_lower for w in ["locked", "banned", "suspended", "can't log in", "access"]):
            results["account_note"] = "Account-related issue detected — may require verification"

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = []
        sentiment = (tool_results or {}).get("sentiment", "neutral")
        if sentiment == "negative":
            parts.append(
                "NOTE: The customer appears frustrated or upset. "
                "Lead with empathy before providing information.\n"
            )
        parts.append(f"Customer message: {query}\n")
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Policy & FAQ knowledge:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Tool results:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Provide a clear, empathetic, and accurate response. "
            "Cite policy sources [N]. Offer specific next steps. "
            "If you cannot resolve the issue, say you will create a support ticket."
        )
        return "\n".join(parts)
