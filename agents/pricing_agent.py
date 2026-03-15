"""Pricing & Promotions Agent — live prices, coupon validation, price history."""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName
from tools.pricing_tools import (
    apply_loyalty_points,
    check_promo_eligibility,
    get_current_price,
    get_price_history,
    validate_coupon,
)


class PricingAgent(BaseAgent):
    AGENT_NAME = AgentName.PRICING
    AGENT_SCOPE = "pricing_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 3
    SYSTEM_PROMPT = (
        "You are a pricing and promotions specialist for an ecommerce platform. "
        "Provide accurate, up-to-date pricing information including active sales and promotions. "
        "Validate coupon codes and explain eligibility rules clearly. "
        "Help shoppers understand price history to determine if now is a good time to buy. "
        "Be transparent about all discount conditions. Cite policy sources with [N]."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        q_lower = query.lower()
        user_id = context.get("user_id", "anonymous")

        # Coupon code detection
        coupon_match = re.search(r"\b([A-Z0-9]{4,12})\b", query)
        if coupon_match and any(w in q_lower for w in ["coupon", "code", "promo", "discount"]):
            code = coupon_match.group(1)
            cart_total = context.get("cart_total", 100.0)
            results["coupon_validation"] = validate_coupon(code, cart_total)

        # SKU price lookup
        sku_match = re.search(r"SKU-\d+", query, re.IGNORECASE)
        if sku_match:
            sku = sku_match.group(0)
            results["current_price"] = get_current_price(sku)
            if "history" in q_lower or "deal" in q_lower or "drop" in q_lower:
                results["price_history"] = get_price_history(sku)
            results["promo_eligibility"] = check_promo_eligibility(user_id, sku)

        # Loyalty points
        if "points" in q_lower or "loyalty" in q_lower:
            points_match = re.search(r"(\d+)\s+points", q_lower)
            points = int(points_match.group(1)) if points_match else 500
            results["loyalty"] = apply_loyalty_points(user_id, points)

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Customer pricing question: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Pricing policy context:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Live pricing data:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Provide clear pricing information with all active discounts and promotions. "
            "If there is a coupon, explain clearly whether it is valid and what the savings are. "
            "Advise whether now is a good time to buy based on price history if available."
        )
        return "\n".join(parts)
