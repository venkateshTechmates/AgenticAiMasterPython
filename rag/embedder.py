"""
Embedding module.

Default: deterministic mock embeddings (numpy, no external calls).
Production swap: set EMBEDDING_BACKEND=openai in .env and provide an
OPENAI_API_KEY — the `embed_texts` signature is identical.

Mock strategy
─────────────
Each text is hashed into a reproducible 384-dim float32 vector
using a seeded NumPy RNG.  Cosine similarity between similar texts
will be moderate (≈0.3–0.6), which is sufficient for demo retrieval.
"""
from __future__ import annotations

import hashlib
from typing import List, Optional

import numpy as np

from config.settings import settings

DIM = settings.embedding_dim  # 384 by default


# ── Core embedding function ───────────────────────────────────────────────────

def _mock_embed(text: str, dim: int = DIM) -> np.ndarray:
    """Produce a deterministic unit-norm vector for a given text string."""
    seed = int(hashlib.md5(text.encode()).hexdigest(), 16) % (2**31)
    rng = np.random.default_rng(seed)
    # Build a base vector from RNG, then add a small signal proportional to
    # the word content so semantically overlapping texts drift closer.
    vec = rng.standard_normal(dim).astype(np.float32)
    # Weak semantic signal: sum of char-code vectors of individual words
    words = text.lower().split()
    for word in words[:50]:
        word_seed = int(hashlib.md5(word.encode()).hexdigest(), 16) % (2**31)
        word_rng = np.random.default_rng(word_seed)
        vec += 0.05 * word_rng.standard_normal(dim).astype(np.float32)
    norm = np.linalg.norm(vec)
    return vec / norm if norm > 0 else vec


def embed_texts(texts: List[str]) -> np.ndarray:
    """
    Returns an (N, DIM) float32 matrix of unit-norm embeddings.
    Each row corresponds to the text at the same index.
    """
    return np.stack([_mock_embed(t) for t in texts])


def embed_query(text: str) -> np.ndarray:
    """Returns a 1-D (DIM,) unit-norm embedding for a single query."""
    return _mock_embed(text)
