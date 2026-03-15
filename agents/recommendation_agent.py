"""Recommendation Agent — personalised recs, complementary items, bundles."""
from __future__ import annotations

import json
from typing import Any, Dict, List

from agents.base import BaseAgent
from core.models import AgentName
from tools.recommendation_tools import (
    get_bundle_suggestions,
    get_personalized_recs,
    get_similar_products,
    get_trending_by_category,
)


class RecommendationAgent(BaseAgent):
    AGENT_NAME = AgentName.RECOMMENDATION
    AGENT_SCOPE = "recommendation_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 3
    SYSTEM_PROMPT = (
        "You are a personalised shopping assistant. "
        "Recommend products that genuinely fit the shopper's needs, preferences, and budget. "
        "Always explain WHY each product is recommended — the reasoning makes recommendations trustworthy. "
        "Be conversational and helpful, not salesy. "
        "Never recommend out-of-stock items without flagging that they are unavailable."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        user_id = context.get("user_id", "anonymous")
        context_skus: List[str] = context.get("viewed_skus", [])

        recs = get_personalized_recs(user_id, context_skus=context_skus, limit=5)

        # If a specific SKU is in context, add similar + bundle suggestions
        results: Dict[str, Any] = {"personalized": recs}
        if context_skus:
            primary_sku = context_skus[0]
            results["similar"] = get_similar_products(primary_sku)
            results["bundle"] = get_bundle_suggestions(primary_sku)

        # Trending in detected category
        q_lower = query.lower()
        category_map = {
            "jacket": "outerwear", "blender": "kitchen_appliances",
            "headphone": "audio", "laptop": "laptops", "bag": "bags",
        }
        for kw, cat in category_map.items():
            if kw in q_lower:
                results["trending"] = get_trending_by_category(cat, limit=3)
                break

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Shopper request: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Product context:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Recommendation data:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Present 3-5 personalised recommendations with prices and clear explanations "
            "of why each fits the shopper's needs. Group complementary items as bundles if relevant."
        )
        return "\n".join(parts)
