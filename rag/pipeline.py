"""
Unified RAG pipeline used by every specialist agent.

Stage order
───────────
Query Rewriter → Hybrid Retriever → Cross-Encoder Reranker → Context Assembler
"""
from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from config.settings import settings
from core.models import Document, RetrievalResult
from rag.context_assembler import assemble_context
from rag.reranker import rerank
from rag.retriever import get_retriever

logger = logging.getLogger(__name__)


# ── Query Rewriter ────────────────────────────────────────────────────────────

_STOP_WORDS = {
    "i", "me", "my", "a", "an", "the", "and", "or", "but", "to", "for",
    "of", "in", "on", "at", "is", "are", "was", "were", "do", "does", "did",
    "have", "has", "had", "with", "that", "this", "it", "its", "be", "been",
    "what", "where", "when", "who", "which", "how", "can", "could", "would",
    "should", "will", "just", "some", "any",
}

def rewrite_query(query: str) -> str:
    """
    Lightweight query rewriter.

    - Lower-cases, strips punctuation clutter
    - Removes stop words to surface content words
    - Expands common abbreviations

    Production upgrade: replace with an LLM call for paraphrasing + slot filling.
    """
    logger.debug("[rewrite] input: %r", query)

    # Basic normalisation
    q = query.strip().lower()
    q = re.sub(r"[^\w\s$]", " ", q)

    # Abbreviation expansions
    expansions = {
        r"\bwaterproof\b": "waterproof water resistant",
        r"\brec\b": "recommendation",
        r"\bord\b": "order",
        r"\brtd\b": "return delivery",
        r"\bpromo\b": "promotion discount",
    }
    applied: List[str] = []
    for pattern, replacement in expansions.items():
        rewritten = re.sub(pattern, replacement, q)
        if rewritten != q:
            applied.append(pattern)
        q = rewritten

    if applied:
        logger.debug("[rewrite] expansions applied: %s", applied)

    # Remove stop words only if query is long enough to afford it
    tokens = q.split()
    original_token_count = len(tokens)
    if len(tokens) > 4:
        tokens = [t for t in tokens if t not in _STOP_WORDS]
        removed = original_token_count - len(tokens)
        if removed:
            logger.debug("[rewrite] stop-word removal dropped %d token(s)", removed)

    result = " ".join(tokens) if tokens else query
    logger.debug("[rewrite] output: %r", result)
    return result


# ── Pipeline result ───────────────────────────────────────────────────────────

@dataclass
class RAGResult:
    original_query: str
    rewritten_query: str
    context_str: str           # assembled context, ready to inject into prompt
    citations: Dict[str, str]  # label → chunk_id
    documents: List[Document]  # final re-ranked docs (for audit)
    retrieval_latency_ms: float
    pipeline_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    stage_latencies_ms: Dict[str, float] = field(default_factory=dict)


# ── Pipeline ──────────────────────────────────────────────────────────────────

async def run_rag_pipeline(
    query: str,
    agent_scope: Optional[str] = None,
    top_k: Optional[int] = None,
    top_n: Optional[int] = None,
) -> RAGResult:
    """
    Execute the full RAG pipeline for a given query.

    Parameters
    ----------
    query       : natural-language query string
    agent_scope : restricts retrieval to chunks tagged for this agent
    top_k       : candidates retrieved before reranking (default from settings)
    top_n       : final ranked results kept (default from settings)
    """
    pipeline_id = uuid.uuid4().hex[:8]
    pipeline_start = time.perf_counter()
    stage_latencies: Dict[str, float] = {}

    k = top_k or settings.retrieval_top_k
    n = top_n or settings.rerank_top_n

    logger.info(
        "[pipeline:%s] START | agent_scope=%r | top_k=%d | top_n=%d | query=%r",
        pipeline_id, agent_scope, k, n, query,
    )

    # ── Stage 1: Query Rewriting ──────────────────────────────────────────────
    t0 = time.perf_counter()
    rewritten = rewrite_query(query)
    stage_latencies["rewrite_ms"] = (time.perf_counter() - t0) * 1000
    logger.info(
        "[pipeline:%s] [1/4] rewrite | %.1f ms | %r → %r",
        pipeline_id, stage_latencies["rewrite_ms"], query, rewritten,
    )
    if rewritten != query.strip().lower():
        logger.debug("[pipeline:%s] query was modified by rewriter", pipeline_id)

    # ── Stage 2: Retrieval ────────────────────────────────────────────────────
    t0 = time.perf_counter()
    retriever = get_retriever()
    logger.debug("[pipeline:%s] [2/4] retriever type: %s", pipeline_id, type(retriever).__name__)

    retrieval_result: RetrievalResult = await retriever.retrieve(
        rewritten, top_k=k, agent_scope=agent_scope
    )
    stage_latencies["retrieval_ms"] = (time.perf_counter() - t0) * 1000

    retrieved_count = len(retrieval_result.documents)
    logger.info(
        "[pipeline:%s] [2/4] retrieval | %.1f ms | %d doc(s) returned (top_k=%d)",
        pipeline_id, stage_latencies["retrieval_ms"], retrieved_count, k,
    )
    if retrieved_count == 0:
        logger.warning(
            "[pipeline:%s] retrieval returned 0 documents for query %r (scope=%r)",
            pipeline_id, rewritten, agent_scope,
        )
    else:
        for i, doc in enumerate(retrieval_result.documents):
            logger.debug(
                "[pipeline:%s]   doc[%d] id=%s score=%.4f source=%s",
                pipeline_id, i,
                getattr(doc, "id", "?"),
                getattr(doc, "score", float("nan")),
                getattr(doc, "source", "?"),
            )

    # ── Stage 3: Reranking ────────────────────────────────────────────────────
    t0 = time.perf_counter()
    final_docs = rerank(rewritten, retrieval_result.documents, top_n=n)
    stage_latencies["rerank_ms"] = (time.perf_counter() - t0) * 1000

    logger.info(
        "[pipeline:%s] [3/4] rerank | %.1f ms | %d → %d doc(s) (top_n=%d)",
        pipeline_id, stage_latencies["rerank_ms"],
        retrieved_count, len(final_docs), n,
    )
    for i, doc in enumerate(final_docs):
        logger.debug(
            "[pipeline:%s]   ranked[%d] id=%s score=%.4f",
            pipeline_id, i,
            getattr(doc, "id", "?"),
            getattr(doc, "score", float("nan")),
        )

    # ── Stage 4: Context Assembly ─────────────────────────────────────────────
    t0 = time.perf_counter()
    context_str, citations = assemble_context(final_docs)
    stage_latencies["assemble_ms"] = (time.perf_counter() - t0) * 1000

    logger.info(
        "[pipeline:%s] [4/4] assemble | %.1f ms | context_len=%d chars | citations=%d",
        pipeline_id, stage_latencies["assemble_ms"],
        len(context_str), len(citations),
    )
    logger.debug("[pipeline:%s] citations: %s", pipeline_id, citations)

    # ── Summary ───────────────────────────────────────────────────────────────
    total_ms = (time.perf_counter() - pipeline_start) * 1000
    logger.info(
        "[pipeline:%s] DONE | total=%.1f ms (rewrite=%.1f, retrieval=%.1f, rerank=%.1f, assemble=%.1f)",
        pipeline_id,
        total_ms,
        stage_latencies["rewrite_ms"],
        stage_latencies["retrieval_ms"],
        stage_latencies["rerank_ms"],
        stage_latencies["assemble_ms"],
    )

    return RAGResult(
        original_query=query,
        rewritten_query=rewritten,
        context_str=context_str,
        citations=citations,
        documents=final_docs,
        retrieval_latency_ms=retrieval_result.retrieval_latency_ms,
        pipeline_id=pipeline_id,
        stage_latencies_ms=stage_latencies,
    )
