"""
Search Agent tools — all return mock data so no external API keys are required.
Production: replace mock functions with real Elasticsearch / Algolia calls.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def semantic_search(
    query: str,
    filters: Optional[Dict[str, Any]] = None,
    max_results: int = 5,
) -> List[Dict[str, Any]]:
    """Vector + BM25 hybrid search over the product catalog."""
    # Mock: returns a subset of our seed products filtered loosely by query keywords
    from knowledge_base.seed_data import _load_products
    products = _load_products()

    q_lower = query.lower()
    keywords = q_lower.split()

    scored = []
    for p in products:
        score = sum(
            1 for kw in keywords
            if kw in p["name"].lower()
            or kw in p.get("description", "").lower()
            or kw in " ".join(p.get("tags", [])).lower()
        )
        # Apply price filter if present
        max_price = (filters or {}).get("price_max")
        if max_price and p["price"] > float(max_price):
            continue
        # Apply category filter
        category = (filters or {}).get("category")
        if category and category.lower() not in p["category"].lower():
            continue
        scored.append((score, p))

    scored.sort(key=lambda x: x[0], reverse=True)
    results = [p for _, p in scored if _ > 0] or [p for _, p in scored]
    return results[:max_results]


def filter_products(
    category: Optional[str] = None,
    brand: Optional[str] = None,
    max_price: Optional[float] = None,
    min_rating: Optional[float] = None,
    in_stock_only: bool = True,
) -> List[Dict[str, Any]]:
    """Apply structured filters to the product catalog."""
    from knowledge_base.seed_data import _load_products
    products = _load_products()
    results = []
    for p in products:
        if in_stock_only and not p.get("in_stock", True):
            continue
        if category and category.lower() not in p["category"].lower():
            continue
        if brand and brand.lower() not in p["brand"].lower():
            continue
        if max_price and p["price"] > max_price:
            continue
        if min_rating and p.get("rating", 0) < min_rating:
            continue
        results.append(p)
    return results


def expand_query(query: str) -> str:
    """Expand query with synonyms and related terms (mock)."""
    expansions: Dict[str, List[str]] = {
        "jacket": ["jacket", "coat", "outerwear", "windbreaker"],
        "blender": ["blender", "mixer", "food processor", "smoothie maker"],
        "headphones": ["headphones", "earphones", "earbuds", "cans"],
        "laptop": ["laptop", "notebook", "computer", "MacBook"],
        "bag": ["bag", "backpack", "pack", "rucksack"],
    }
    expanded = query
    for term, synonyms in expansions.items():
        if term in query.lower():
            expanded = f"{query} {' '.join(synonyms)}"
            break
    return expanded


def get_trending(category: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
    """Return trending products, optionally filtered by category."""
    from knowledge_base.seed_data import _load_products
    products = _load_products()
    if category:
        products = [p for p in products if p["category"].lower() == category.lower()]
    # Sort by review_count as a proxy for trending
    products.sort(key=lambda p: p.get("review_count", 0), reverse=True)
    return products[:limit]
