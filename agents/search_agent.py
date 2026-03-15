"""Search Agent — semantic product discovery, query expansion, filter extraction."""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName, AgentRequest
from tools.search_tools import expand_query, filter_products, get_trending, semantic_search


class SearchAgent(BaseAgent):
    AGENT_NAME = AgentName.SEARCH
    AGENT_SCOPE = "search_agent"
    RAG_TOP_K = 20
    RAG_TOP_N = 5
    SYSTEM_PROMPT = (
        "You are an expert ecommerce search assistant. "
        "Your goal is to understand what the shopper is looking for and surface the most relevant products. "
        "Parse intent, extract filters (brand, category, price range, attributes, use-case), "
        "and present results clearly. Explain why each product matches the query. "
        "Use [N] citations to reference retrieved product information. "
        "If no products match, suggest alternatives or ask a clarifying question."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        # Extract price filter from query
        price_match = re.search(r"under\s+\$?(\d+)", query, re.IGNORECASE)
        max_price = float(price_match.group(1)) if price_match else None

        # Extract category hints
        categories = {
            "jacket": "outerwear", "coat": "outerwear",
            "blender": "kitchen_appliances", "headphones": "audio",
            "laptop": "laptops", "bag": "bags", "backpack": "bags",
            "tent": "outdoor_camping", "tumbler": "drinkware",
        }
        detected_category = next(
            (v for k, v in categories.items() if k in query.lower()), None
        )

        expanded = expand_query(query)
        results = semantic_search(
            expanded,
            filters={"price_max": max_price, "category": detected_category},
            max_results=5,
        )
        trending = get_trending(category=detected_category, limit=3) if detected_category else []

        return {
            "search_results": results,
            "trending": trending,
            "parsed_filters": {
                "max_price": max_price,
                "category": detected_category,
                "expanded_query": expanded,
            },
        }

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Shopper query: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Retrieved product context:\n{rag_result.context_str}\n")
        if tool_results:
            results = tool_results.get("search_results", [])
            filters = tool_results.get("parsed_filters", {})
            parts.append(f"Detected filters: {json.dumps(filters)}\n")
            if results:
                product_list = "\n".join(
                    f"- {p['name']} | ${p.get('sale_price') or p['price']} | "
                    f"Rating: {p.get('rating', 'N/A')} | In stock: {p.get('in_stock')}"
                    for p in results
                )
                parts.append(f"Matching products:\n{product_list}\n")
            trending = tool_results.get("trending", [])
            if trending:
                trending_list = ", ".join(t["name"] for t in trending)
                parts.append(f"Trending in category: {trending_list}\n")
        parts.append(
            "Present the top matching products with prices, ratings, and a brief highlight "
            "of why each matches the query. Mention if any items are on sale. "
            "Suggest the best pick if you can justify it."
        )
        return "\n".join(parts)
