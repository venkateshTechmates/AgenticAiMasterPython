"""
Graph visualization endpoints.

Exposes the LangGraph topology (nodes + edges) as JSON and Mermaid
so the frontend can render an interactive or static diagram.

GET /v1/graph/topology   → full node/edge JSON + Mermaid string
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter

from graph.workflow import graph

router = APIRouter(prefix="/v1", tags=["Graph Visualization"])


# ── Agent metadata for frontend rendering ────────────────────────────────────
AGENT_META: Dict[str, Dict[str, str]] = {
    "__start__":           {"emoji": "▶",  "label": "START",              "group": "control"},
    "__end__":             {"emoji": "🏁", "label": "END",                "group": "control"},
    "classify_intent":     {"emoji": "🧠", "label": "Classify Intent",    "group": "orchestrator"},
    "invoke_agents":       {"emoji": "⚡", "label": "Invoke Agents",      "group": "orchestrator"},
    "synthesize_response": {"emoji": "✍️",  "label": "Synthesize Response","group": "orchestrator"},
    # Specialist agents (if they ever appear as graph nodes)
    "search_agent":        {"emoji": "🔍", "label": "Search",       "group": "agent"},
    "catalog_agent":       {"emoji": "📦", "label": "Catalog",      "group": "agent"},
    "recommendation_agent":{"emoji": "⭐", "label": "Recommend",    "group": "agent"},
    "order_agent":         {"emoji": "📋", "label": "Orders",       "group": "agent"},
    "support_agent":       {"emoji": "🎧", "label": "Support",      "group": "agent"},
    "pricing_agent":       {"emoji": "💰", "label": "Pricing",      "group": "agent"},
    "fraud_agent":         {"emoji": "🛡️", "label": "Fraud",        "group": "agent"},
    "analytics_agent":     {"emoji": "📊", "label": "Analytics",    "group": "agent"},
}


def _default_meta(node_id: str) -> Dict[str, str]:
    return {"emoji": "⚙️", "label": node_id.replace("_", " ").title(), "group": "unknown"}


@router.get("/graph/topology")
async def graph_topology() -> Dict[str, Any]:
    """
    Return the LangGraph topology as JSON + Mermaid.

    The response includes decorated node metadata (emoji, label, group)
    so the React-Flow or Mermaid renderer has everything it needs.
    """
    g = graph.get_graph()
    raw = g.to_json()  # {"nodes": [...], "edges": [...]}

    # Enrich nodes with display metadata
    nodes: List[Dict[str, Any]] = []
    for n in raw.get("nodes", []):
        nid = n["id"]
        meta = AGENT_META.get(nid, _default_meta(nid))
        nodes.append({
            "id": nid,
            "label": meta["label"],
            "emoji": meta["emoji"],
            "group": meta["group"],
            "type": n.get("type", "runnable"),
        })

    # Enrich edges with conditional flag
    edges: List[Dict[str, Any]] = []
    for e in raw.get("edges", []):
        edges.append({
            "source": e["source"],
            "target": e["target"],
            "conditional": e.get("conditional", False),
            "label": e.get("data", ""),
        })

    # Also supply the 8 specialist agents as a sub-graph hint
    specialist_agents = [
        {**AGENT_META[k], "id": k}
        for k in AGENT_META
        if AGENT_META[k]["group"] == "agent"
    ]

    mermaid = ""
    try:
        mermaid = g.draw_mermaid()
    except Exception:
        pass  # draw_mermaid may fail if optional deps missing

    return {
        "nodes": nodes,
        "edges": edges,
        "specialist_agents": specialist_agents,
        "mermaid": mermaid,
    }
