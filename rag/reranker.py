"""
Reranker that re-scores retrieved documents for tighter relevance.

Default: keyword-overlap + position-weighted scoring (no model required).

Production swap: replace `_mock_rerank_score` with a real cross-encoder
(e.g. cross-encoder/ms-marco-MiniLM-L6-v2 via sentence-transformers or
a Cohere /rerank API call) without changing any caller code.
"""
from __future__ import annotations

import re
from typing import List, Set

from core.models import Document


def _tokenize(text: str) -> Set[str]:
    """Lowercase alpha-only token set for overlap computation."""
    return set(re.findall(r"[a-z]+", text.lower()))


def _mock_rerank_score(query: str, doc_text: str) -> float:
    """
    Lightweight keyword-overlap cross-encoder substitute.

    Score = (query token recall) * sqrt(matching_term_count + 1)
    This approximates the behaviour of a real cross-encoder well enough
    for demonstration purposes.
    """
    q_tokens = _tokenize(query)
    d_tokens = _tokenize(doc_text)
    if not q_tokens:
        return 0.0
    overlap = q_tokens & d_tokens
    recall = len(overlap) / len(q_tokens)
    depth_bonus = len(overlap) ** 0.5
    return recall * depth_bonus


def rerank(
    query: str,
    documents: List[Document],
    top_n: int = 5,
) -> List[Document]:
    """
    Re-score documents against the query and return the top-n.

    The `score` field of each returned Document is updated to the reranker
    score so downstream components always see the most current relevance score.
    """
    if not documents:
        return []

    scored: List[Document] = []
    for doc in documents:
        rerank_score = _mock_rerank_score(query, doc.text)
        # Blend with original retrieval score (70% reranker, 30% retrieval)
        blended = 0.7 * rerank_score + 0.3 * doc.score
        scored.append(doc.model_copy(update={"score": blended}))

    scored.sort(key=lambda d: d.score, reverse=True)
    return scored[:top_n]
