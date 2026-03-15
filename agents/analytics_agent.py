"""Analytics & Insights Agent — merchant BI, Text2SQL, sales summaries."""
from __future__ import annotations

import json
import re
from typing import Any, Dict

from agents.base import BaseAgent
from core.models import AgentName
from tools.analytics_tools import (
    generate_report,
    get_conversion_funnel,
    get_inventory_health,
    get_sales_summary,
    run_analytics_query,
)


class AnalyticsAgent(BaseAgent):
    AGENT_NAME = AgentName.ANALYTICS
    AGENT_SCOPE = "analytics_agent"
    RAG_TOP_K = 10
    RAG_TOP_N = 3
    SYSTEM_PROMPT = (
        "You are a business intelligence analyst for an ecommerce merchant. "
        "Answer questions about sales performance, inventory health, conversion rates, "
        "and product trends with precise data. "
        "When presenting numbers, provide context (e.g., % change vs prior period). "
        "Flag anomalies proactively. Suggest actionable next steps. "
        "Only present metrics that are supported by the data returned from tools."
    )

    async def _call_tools(self, query: str, context: Dict[str, Any]) -> Dict[str, Any]:
        results: Dict[str, Any] = {}
        q_lower = query.lower()

        # Detect time period
        period_map = {
            "today": "today",
            "this week": "last_7_days",
            "last week": "previous_7_days",
            "this month": "last_30_days",
            "last month": "previous_30_days",
        }
        period = next((v for k, v in period_map.items() if k in q_lower), "last_30_days")

        # Detect category
        category_match = re.search(
            r"(jacket|outerwear|blender|kitchen|laptop|audio|bag|tent|camping)\s*sales?",
            q_lower,
        )
        category = category_match.group(1) if category_match else None

        # Route to relevant tools
        if any(w in q_lower for w in ["sale", "revenue", "performance", "how did"]):
            results["sales_summary"] = get_sales_summary(period, category)

        if any(w in q_lower for w in ["inventory", "stock", "stockout", "restock"]):
            results["inventory_health"] = get_inventory_health()

        if any(w in q_lower for w in ["conversion", "funnel", "checkout", "cart"]):
            results["conversion_funnel"] = get_conversion_funnel(period)

        if any(w in q_lower for w in ["report", "export", "csv", "pdf", "download"]):
            fmt = "csv" if "csv" in q_lower else "pdf" if "pdf" in q_lower else "json"
            results["report"] = generate_report("sales_summary", period, fmt)

        # Fallback: generate a query and run it
        if not results:
            mock_sql = f"SELECT category, SUM(revenue) FROM sales WHERE period='{period}' GROUP BY category"
            results["query_result"] = run_analytics_query(mock_sql)

        return results

    def _build_user_prompt(self, query, rag_result, context, tool_results):
        parts = [f"Merchant question: {query}\n"]
        if rag_result.context_str and "No relevant" not in rag_result.context_str:
            parts.append(f"Context:\n{rag_result.context_str}\n")
        if tool_results:
            parts.append(f"Analytics data:\n{json.dumps(tool_results, indent=2)}\n")
        parts.append(
            "Provide a concise, data-driven answer. Highlight key metrics and trends. "
            "Flag any anomalies. Suggest 1-2 actionable recommendations based on the data. "
            "Do not fabricate numbers — only use data from the tools."
        )
        return "\n".join(parts)
