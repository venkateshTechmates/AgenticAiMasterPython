"""
In-memory vector store backed by NumPy matrix multiplication.

Swap for Pinecone, Weaviate, or pgvector in production by implementing
the `VectorStore` abstract interface below.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import numpy as np

from rag.chunker import Chunk
from rag.embedder import embed_texts, embed_query


# ── Abstract interface ─────────────────────────────────────────────────────────

class VectorStore(ABC):
    @abstractmethod
    def add_chunks(self, chunks: List[Chunk]) -> None: ...

    @abstractmethod
    def similarity_search(
        self,
        query: str,
        top_k: int = 20,
        agent_scope: Optional[str] = None,
    ) -> List["SearchHit"]: ...

    @abstractmethod
    def __len__(self) -> int: ...


@dataclass
class SearchHit:
    chunk: Chunk
    score: float


# ── In-memory implementation ──────────────────────────────────────────────────

class   InMemoryVectorStore(VectorStore):
    """
    Stores all chunk embeddings in a contiguous float32 matrix.
    Similarity is computed via batched dot-product (vectors are unit-norm,
    so dot-product == cosine similarity).
    """

    def __init__(self) -> None:
        self._chunks: List[Chunk] = []
        self._matrix: Optional[np.ndarray] = None   # shape (N, DIM)

    # -- mutations -------------------------------------------------------------

    def add_chunks(self, chunks: List[Chunk]) -> None:
        if not chunks:
            return
        texts = [c.text for c in chunks]
        embeddings = embed_texts(texts)                # (N, DIM)
        self._chunks.extend(chunks)
        if self._matrix is None:
            self._matrix = embeddings
        else:
            self._matrix = np.vstack([self._matrix, embeddings])

    def clear(self) -> None:
        self._chunks = []
        self._matrix = None

    # -- queries ---------------------------------------------------------------

    def similarity_search(
        self,
        query: str,
        top_k: int = 20,
        agent_scope: Optional[str] = None,
    ) -> List[SearchHit]:
        if self._matrix is None or len(self._chunks) == 0:
            return []

        query_vec = embed_query(query)                 # (DIM,)
        scores = self._matrix @ query_vec              # (N,)

        # Optional scope filter: mask out irrelevant chunks
        if agent_scope:
            mask = np.array(
                [agent_scope in c.agent_scope for c in self._chunks], dtype=bool
            )
            scores = np.where(mask, scores, -np.inf)

        k = min(top_k, len(self._chunks))
        top_indices = np.argpartition(scores, -k)[-k:]
        top_indices = top_indices[np.argsort(scores[top_indices])[::-1]]

        hits = []
        for idx in top_indices:
            if scores[idx] == -np.inf:
                continue
            hits.append(SearchHit(chunk=self._chunks[idx], score=float(scores[idx])))
        return hits

    # -- helpers ---------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._chunks)

    def get_by_scope(self, agent_scope: str) -> List[Chunk]:
        return [c for c in self._chunks if agent_scope in c.agent_scope]


# ── Singleton store ────────────────────────────────────────────────────────────

_store: Optional[InMemoryVectorStore] = None


def get_vector_store() -> InMemoryVectorStore:
    global _store
    if _store is None:
        _store = InMemoryVectorStore()
    return _store
