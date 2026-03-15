"""Catalog Agent — deep product knowledge, specs, comparisons, inventory."""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName
from tools.catalog_tools import check_inventory, compare_products, get_product_details, get_variants


class CatalogAgent(BaseAgent):
    AGENT_NAME = AgentName.CATALOG
    AGENT_SCOPE = "catalog_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 5
    SYSTEM_PROMPT = (
        "You are a knowledgeable product specialist for an ecommerce platform. "
        "Answer detailed questions about product specifications, features, compatibility, "
        "and availability. Compare products objectively when asked. "
        "Always ground your answers in the retrieved product data and cite sources with [N]. "
        "For availability questions, use real-time inventory data from tools."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        q_lower = query.lower()

        # Detect SKU mentions
        sku_match = re.findall(r"SKU-\d+", query, re.IGNORECASE)

        if "compare" in q_lower and len(sku_match) >= 2:
            results["comparison"] = compare_products(sku_match[:5])
        elif sku_match:
            sku = sku_match[0]
            results["product_details"] = get_product_details(sku)
            results["inventory"] = check_inventory(sku)
            if any(w in q_lower for w in ["size", "color", "variant"]):
                results["variants"] = get_variants(sku)

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Customer question: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Product knowledge base:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Live data from tools:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Answer the question using the product data above. Be specific about specs, "
            "compatibility, and availability. Cite the knowledge base with [N] references."
        )
        return "\n".join(parts)
