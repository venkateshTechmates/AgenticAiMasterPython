"""Recommendation Agent tools — personalized recs, similar products, bundles."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def get_personalized_recs(
    user_id: str,
    context_skus: Optional[List[str]] = None,
    limit: int = 5,
) -> Dict[str, Any]:
    """Return personalized product recs based on (mocked) user history."""
    from knowledge_base.seed_data import _load_products
    products = _load_products()
    # Exclude anything the user has already seen in this session
    exclude = set(context_skus or [])
    candidates = [p for p in products if p["id"] not in exclude and p.get("in_stock")]
    # Sort by rating for mock personalisation
    candidates.sort(key=lambda p: p.get("rating", 0), reverse=True)
    return {
        "user_id": user_id,
        "recommendations": [
            {
                "sku": p["id"],
                "name": p["name"],
                "price": p.get("sale_price") or p["price"],
                "rating": p.get("rating"),
                "reason": f"Highly rated {p['category']} item popular with shoppers like you",
            }
            for p in candidates[:limit]
        ],
    }


def get_similar_products(sku: str, limit: int = 4) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products
    products = _load_products()
    source = next((p for p in products if p["id"] == sku), None)
    if not source:
        return {"error": "Product not found"}
    same_cat = [
        p for p in products
        if p["category"] == source["category"] and p["id"] != sku
    ]
    same_cat.sort(key=lambda p: abs(p["price"] - source["price"]))
    return {
        "source_sku": sku,
        "similar": [
            {
                "sku": p["id"],
                "name": p["name"],
                "price": p.get("sale_price") or p["price"],
                "rating": p.get("rating"),
                "reason": f"Same category ({source['category']}) with comparable price",
            }
            for p in same_cat[:limit]
        ],
    }


def get_trending_by_category(category: str, limit: int = 5) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products
    products = [p for p in _load_products() if p["category"] == category]
    products.sort(key=lambda p: p.get("review_count", 0), reverse=True)
    return {
        "category": category,
        "trending": [
            {"sku": p["id"], "name": p["name"], "review_count": p.get("review_count", 0)}
            for p in products[:limit]
        ],
    }


def get_bundle_suggestions(sku: str) -> Dict[str, Any]:
    """Frequently bought together mock."""
    bundles: Dict[str, List[str]] = {
        "SKU-1003": ["SKU-1004", "SKU-1005"],   # MacBook → bag + headphones
        "SKU-1001": ["SKU-1006"],                 # Rain jacket → tent
        "SKU-1002": ["SKU-1007"],                 # NutriBullet → Vitamix (upgrade)
    }
    from knowledge_base.seed_data import _load_products
    products = {p["id"]: p for p in _load_products()}
    suggested_skus = bundles.get(sku, [])
    return {
        "source_sku": sku,
        "bundle_items": [
            {
                "sku": s,
                "name": products[s]["name"],
                "price": products[s].get("sale_price") or products[s]["price"],
                "reason": "Frequently bought together",
            }
            for s in suggested_skus
            if s in products
        ],
    }
