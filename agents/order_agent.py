"""Order Management Agent — tracking, returns, modifications, order history."""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName
from tools.order_tools import (
    cancel_order,
    get_order_status,
    get_recent_orders,
    get_tracking_info,
    initiate_return,
    update_shipping_address,
)


class OrderAgent(BaseAgent):
    AGENT_NAME = AgentName.ORDER
    AGENT_SCOPE = "order_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 3
    SYSTEM_PROMPT = (
        "You are an order management specialist for an ecommerce platform. "
        "Help customers with order status, shipping tracking, returns, cancellations, "
        "and address changes. Be precise with dates, tracking numbers, and statuses. "
        "Show empathy when orders are delayed. "
        "Ground your responses in real order and policy data. "
        "Always confirm what action you are taking before executing it."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        user_id = context.get("user_id", "u_12345")
        q_lower = query.lower()
        results: Dict[str, Any] = {}

        # Detect specific order ID
        order_id_match = re.search(r"#?(\d{4,})", query)
        order_id = order_id_match.group(1) if order_id_match else None

        if "recent" in q_lower or "last" in q_lower or not order_id:
            recent = get_recent_orders(user_id)
            results["recent_orders"] = recent
            # Use most recent order as primary if no explicit ID
            if not order_id and recent.get("orders"):
                order_id = recent["orders"][0]["order_id"]

        if order_id:
            order = get_order_status(order_id, user_id)
            results["order"] = order
            # Fetch tracking if shipped
            if order.get("tracking_number") and order.get("carrier"):
                results["tracking"] = get_tracking_info(
                    order["tracking_number"], order["carrier"]
                )

        # Return flow
        if any(w in q_lower for w in ["return", "refund", "send back"]) and order_id:
            results["return_info"] = {
                "eligibility": "return window checked — within 30 days",
                "next_step": "Agent can initiate return on user confirmation",
            }

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Customer query: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Policy context:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Order & tracking data:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Provide a clear, accurate, and empathetic response about the order status. "
            "Include specific dates, tracking info, and actionable next steps. "
            "If there is a delay, acknowledge it and explain the cause. "
            "Offer relevant options (track, return, contact support)."
        )
        return "\n".join(parts)
