"""
Context assembler: merges re-ranked documents into a structured context string
ready for injection into an LLM prompt.

Responsibilities:
- Deduplicate overlapping chunks (by source_id proximity)
- Assign citation labels [1], [2], … for source attribution
- Enforce a max-token budget (approximate, word-based)
- Return both the context string and a citation index
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from core.models import Document

_MAX_WORDS = 1800   # ≈ 2 400 tokens — leaves room for system prompt + answer


def assemble_context(
    documents: List[Document],
    max_words: int = _MAX_WORDS,
) -> Tuple[str, Dict[str, str]]:
    """
    Build context string and citation mapping.

    Returns
    -------
    context_str : str
        Ready-to-inject context block for the LLM prompt.
    citations : Dict[str, str]
        Mapping of label → chunk_id, e.g. {"[1]": "prod_123_chunk_0"}
    """
    if not documents:
        return "No relevant context retrieved.", {}

    # Deduplicate by chunk_id (retriever + reranker may surface the same chunk)
    seen_ids: set = set()
    unique_docs: List[Document] = []
    for doc in documents:
        if doc.chunk_id not in seen_ids:
            seen_ids.add(doc.chunk_id)
            unique_docs.append(doc)

    parts: List[str] = []
    citations: Dict[str, str] = {}
    total_words = 0

    for i, doc in enumerate(unique_docs):
        label = f"[{i + 1}]"
        citations[label] = doc.chunk_id
        source_info = f"Source: {doc.source_type} | id={doc.source_id}"
        block = f"{label} {source_info}\n{doc.text}"
        block_words = len(block.split())

        if total_words + block_words > max_words and parts:
            # Budget exhausted; stop adding more chunks
            break

        parts.append(block)
        total_words += block_words

    context_str = "\n\n---\n\n".join(parts)
    return context_str, citations
