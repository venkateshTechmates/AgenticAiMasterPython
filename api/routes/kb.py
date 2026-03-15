"""Knowledge base management endpoints (admin/internal only)."""
from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Header

from config.settings import settings
from knowledge_base.loader import load_knowledge_base
from rag.vector_store import get_vector_store

router = APIRouter(prefix="/v1/kb", tags=["Knowledge Base"])
logger = logging.getLogger(__name__)

_last_ingestion: Dict[str, Any] = {"status": "never_run", "chunks_indexed": 0}


def _require_internal(x_internal_key: str = Header(default="")):
    """Minimal internal-API key guard (swap for proper RBAC in production)."""
    if x_internal_key != settings.secret_key:
        raise HTTPException(status_code=403, detail="Forbidden — internal endpoint")


@router.post("/ingest", dependencies=[Depends(_require_internal)])
async def trigger_ingest(background_tasks: BackgroundTasks) -> Dict[str, Any]:
    """Trigger a full knowledge-base reload in the background."""
    def _reload():
        global _last_ingestion
        try:
            load_knowledge_base()
            vs = get_vector_store()
            _last_ingestion = {"status": "completed", "chunks_indexed": len(vs)}
        except Exception as exc:
            _last_ingestion = {"status": "failed", "error": str(exc)}

    background_tasks.add_task(_reload)
    return {"status": "ingestion_started", "message": "Knowledge base reload queued"}


@router.get("/status")
async def kb_status() -> Dict[str, Any]:
    vs = get_vector_store()
    return {
        "chunks_indexed": len(vs),
        "last_ingestion": _last_ingestion,
    }


@router.post("/query", dependencies=[Depends(_require_internal)])
async def debug_query(body: Dict[str, Any]) -> Dict[str, Any]:
    """Debug retrieval — internal only."""
    from rag.pipeline import run_rag_pipeline
    query = body.get("query", "")
    agent_scope = body.get("agent_scope")
    result = await run_rag_pipeline(query, agent_scope=agent_scope)
    return {
        "query": result.original_query,
        "rewritten_query": result.rewritten_query,
        "retrieval_latency_ms": result.retrieval_latency_ms,
        "documents": [
            {
                "chunk_id": d.chunk_id,
                "source_id": d.source_id,
                "source_type": d.source_type,
                "score": d.score,
                "text_preview": d.text[:200],
            }
            for d in result.documents
        ],
    }
