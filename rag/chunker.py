"""Document chunking utilities."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class RawDocument:
    """Input to the chunker — a single source document."""
    source_id: str
    source_type: str                     # product_catalog | policy | faq | order | review
    agent_scope: List[str]               # which agents may retrieve this
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Chunk:
    chunk_id: str
    source_id: str
    source_type: str
    agent_scope: List[str]
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)


def chunk_document(
    doc: RawDocument,
    chunk_size: int = 512,
    overlap: int = 64,
) -> List[Chunk]:
    """
    Simple word-count-based sliding window chunker.

    For policy docs the caller should pass a smaller chunk_size (256) for
    tighter retrieval. Product descriptions default to 512 tokens.
    """
    words = doc.text.split()
    chunks: List[Chunk] = []
    idx = 0
    chunk_num = 0

    while idx < len(words):
        end = min(idx + chunk_size, len(words))
        chunk_text = " ".join(words[idx:end])
        chunks.append(
            Chunk(
                chunk_id=f"{doc.source_id}_chunk_{chunk_num}",
                source_id=doc.source_id,
                source_type=doc.source_type,
                agent_scope=doc.agent_scope,
                text=chunk_text,
                metadata={**doc.metadata, "chunk_index": chunk_num},
            )
        )
        chunk_num += 1
        if end == len(words):
            break
        idx += chunk_size - overlap

    return chunks


def chunk_documents(
    docs: List[RawDocument],
    chunk_size: int = 512,
    overlap: int = 64,
) -> List[Chunk]:
    result: List[Chunk] = []
    for doc in docs:
        result.extend(chunk_document(doc, chunk_size, overlap))
    return result
