"""Health check and agent status endpoints."""
from __future__ import annotations

import time
from typing import Any, Dict, List

from fastapi import APIRouter

from core.models import AgentName
from core.session import session_store
from rag.vector_store import get_vector_store

router = APIRouter(prefix="/v1", tags=["Health"])

_start_time = time.time()


@router.get("/health")
async def health() -> Dict[str, Any]:
    vs = get_vector_store()
    try:
        store_stats = session_store.stats() if hasattr(session_store, "stats") else {}
    except Exception:
        store_stats = {}

    return {
        "status": "ok",
        "uptime_seconds": round(time.time() - _start_time, 1),
        "knowledge_base": {
            "chunks_indexed": len(vs),
        },
        "session_store": store_stats,
    }


@router.get("/agents/health")
async def agents_health() -> Dict[str, Any]:
    """Per-agent health summary. In production, agents would report real metrics."""
    agents: List[Dict[str, Any]] = []
    for agent_name in AgentName:
        if agent_name == AgentName.ORCHESTRATOR:
            continue
        agents.append({
            "agent": agent_name.value,
            "status": "healthy",
            "p95_latency_ms": None,   # populated by Prometheus in production
            "error_rate": None,
            "last_updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        })
    return {"agents": agents, "total": len(agents)}
