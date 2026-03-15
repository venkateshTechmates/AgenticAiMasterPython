"""Catalog Agent tools — product detail, comparison, inventory, variant queries."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def get_product_details(sku: str) -> Optional[Dict[str, Any]]:
    from knowledge_base.seed_data import _load_products
    for p in _load_products():
        if p["id"] == sku:
            return p
    return {"error": f"Product {sku} not found"}


def check_inventory(sku: str) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products
    for p in _load_products():
        if p["id"] == sku:
            return {
                "sku": sku,
                "in_stock": p.get("in_stock", False),
                "units_available": 42 if p.get("in_stock") else 0,
                "restock_eta": None if p.get("in_stock") else "2026-03-15",
            }
    return {"sku": sku, "error": "Not found"}


def compare_products(skus: List[str]) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products
    all_products = {p["id"]: p for p in _load_products()}
    compared = []
    for sku in skus:
        if sku in all_products:
            p = all_products[sku]
            compared.append({
                "sku": sku,
                "name": p["name"],
                "brand": p["brand"],
                "price": p["price"],
                "rating": p.get("rating"),
                "in_stock": p.get("in_stock"),
                "attributes": p.get("attributes", {}),
            })
        else:
            compared.append({"sku": sku, "error": "Not found"})
    return {"comparison": compared, "count": len(compared)}


def get_variants(sku: str) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products
    for p in _load_products():
        if p["id"] == sku:
            attrs = p.get("attributes", {})
            return {
                "sku": sku,
                "name": p["name"],
                "colors": attrs.get("available_colors", []),
                "sizes": attrs.get("available_sizes", []),
            }
    return {"sku": sku, "error": "Not found"}
