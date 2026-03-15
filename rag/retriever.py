"""
Hybrid retriever: dense vector search + BM25 sparse search, fused via RRF.

Reciprocal Rank Fusion (RRF) formula:
    score(d) = Σ  1 / (k + rank_i(d))
where k=60 per the original paper.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional

from rank_bm25 import BM25Okapi

from core.models import Document, RetrievalResult
from rag.chunker import Chunk
from rag.vector_store import InMemoryVectorStore, get_vector_store, SearchHit

_RRF_K = 60


# ── Sparse (BM25) index ───────────────────────────────────────────────────────

class BM25Index:
    """Lightweight wrapper around rank-bm25 BM25Okapi."""

    def __init__(self) -> None:
        self._chunks: List[Chunk] = []
        self._bm25: Optional[BM25Okapi] = None

    def build(self, chunks: List[Chunk]) -> None:
        self._chunks = chunks
        tokenized = [c.text.lower().split() for c in chunks]
        self._bm25 = BM25Okapi(tokenized) if tokenized else None

    def search(self, query: str, top_k: int = 20, agent_scope: Optional[str] = None) -> List[SearchHit]:
        if self._bm25 is None or not self._chunks:
            return []
        tokens = query.lower().split()
        scores = self._bm25.get_scores(tokens)
        hits: List[SearchHit] = []
        for idx, score in enumerate(scores):
            chunk = self._chunks[idx]
            if agent_scope and agent_scope not in chunk.agent_scope:
                continue
            hits.append(SearchHit(chunk=chunk, score=float(score)))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:top_k]


# ── RRF Fusion ────────────────────────────────────────────────────────────────

def _rrf_fuse(
    dense_hits: List[SearchHit],
    sparse_hits: List[SearchHit],
    k: int = _RRF_K,
) -> List[SearchHit]:
    scores: Dict[str, float] = {}
    chunk_map: Dict[str, Chunk] = {}

    for rank, hit in enumerate(dense_hits):
        cid = hit.chunk.chunk_id
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank + 1)
        chunk_map[cid] = hit.chunk

    for rank, hit in enumerate(sparse_hits):
        cid = hit.chunk.chunk_id
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank + 1)
        chunk_map[cid] = hit.chunk

    fused = [SearchHit(chunk=chunk_map[cid], score=s) for cid, s in scores.items()]
    fused.sort(key=lambda h: h.score, reverse=True)
    return fused


def _hit_to_document(hit: SearchHit) -> Document:
    return Document(
        chunk_id=hit.chunk.chunk_id,
        source_type=hit.chunk.source_type,
        source_id=hit.chunk.source_id,
        agent_scope=hit.chunk.agent_scope,
        text=hit.chunk.text,
        metadata=hit.chunk.metadata,
        score=hit.score,
    )


# ── Hybrid Retriever ──────────────────────────────────────────────────────────

class HybridRetriever:
    """
    Combines dense (vector) and sparse (BM25) retrieval using RRF fusion.

    Usage::

        retriever = HybridRetriever(vector_store, bm25_index)
        result = await retriever.retrieve("waterproof jacket", top_k=20, agent_scope="search_agent")
    """

    def __init__(self, vector_store: InMemoryVectorStore, bm25_index: BM25Index) -> None:
        self._vector_store = vector_store
        self._bm25 = bm25_index

    async def retrieve(
        self,
        query: str,
        top_k: int = 20,
        agent_scope: Optional[str] = None,
    ) -> RetrievalResult:
        t0 = time.perf_counter()

        dense_hits = self._vector_store.similarity_search(
            query, top_k=top_k, agent_scope=agent_scope
        )
        sparse_hits = self._bm25.search(query, top_k=top_k, agent_scope=agent_scope)
        fused = _rrf_fuse(dense_hits, sparse_hits)[:top_k]

        latency = (time.perf_counter() - t0) * 1000
        return RetrievalResult(
            query=query,
            documents=[_hit_to_document(h) for h in fused],
            retrieval_latency_ms=round(latency, 2),
        )


# ── Module-level singleton ─────────────────────────────────────────────────────

_bm25_index: Optional[BM25Index] = None
_retriever: Optional[HybridRetriever] = None


def get_retriever() -> HybridRetriever:
    global _bm25_index, _retriever
    if _retriever is None:
        vs = get_vector_store()
        _bm25_index = BM25Index()
        _bm25_index.build(vs._chunks)
        _retriever = HybridRetriever(vs, _bm25_index)
    return _retriever


def rebuild_retriever() -> HybridRetriever:
    """Call this after new chunks are loaded into the vector store."""
    global _bm25_index, _retriever
    vs = get_vector_store()
    _bm25_index = BM25Index()
    _bm25_index.build(vs._chunks)
    _retriever = HybridRetriever(vs, _bm25_index)
    return _retriever
