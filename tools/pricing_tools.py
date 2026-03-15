"""Pricing & Promotions Agent tools."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def get_current_price(sku: str) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_products, _load_promotions
    for p in _load_products():
        if p["id"] == sku:
            active_promos = [
                pr for pr in _load_promotions()
                if pr["status"] == "active"
                and (
                    "all" in pr["applicable_categories"]
                    or p["category"] in pr["applicable_categories"]
                )
            ]
            promo_names = [pr["promo_id"] for pr in active_promos]
            sale = p.get("sale_price")
            return {
                "sku": sku,
                "name": p["name"],
                "regular_price": p["price"],
                "sale_price": sale,
                "current_price": sale if sale else p["price"],
                "savings": round(p["price"] - sale, 2) if sale else 0,
                "applicable_promos": promo_names,
            }
    return {"sku": sku, "error": "Not found"}


def validate_coupon(code: str, cart_total: float, category: Optional[str] = None) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_promotions
    for promo in _load_promotions():
        if promo["promo_id"].upper() == code.upper():
            if promo["status"] != "active":
                return {"code": code, "valid": False, "reason": "Coupon has expired"}
            if cart_total < promo["min_order_value"]:
                return {
                    "code": code,
                    "valid": False,
                    "reason": f"Minimum order value ${promo['min_order_value']:.2f} not met",
                }
            discount = 0.0
            if promo["type"] == "percentage_discount":
                discount = round(cart_total * promo["discount_pct"] / 100, 2)
            elif promo["type"] == "fixed_discount":
                discount = promo.get("discount_amount", 0)
            return {
                "code": code,
                "valid": True,
                "description": promo["description"],
                "discount_amount": discount,
                "new_total": round(cart_total - discount, 2),
            }
    return {"code": code, "valid": False, "reason": "Coupon code not recognised"}


def check_promo_eligibility(user_id: str, sku: str) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_promotions, _load_products
    product = next((p for p in _load_products() if p["id"] == sku), None)
    if not product:
        return {"error": "Product not found"}
    eligible = [
        {"code": pr["promo_id"], "description": pr["description"]}
        for pr in _load_promotions()
        if pr["status"] == "active"
        and (
            "all" in pr["applicable_categories"]
            or product["category"] in pr["applicable_categories"]
        )
    ]
    return {"user_id": user_id, "sku": sku, "eligible_promotions": eligible}


def get_price_history(sku: str, days: int = 30) -> Dict[str, Any]:
    """Mock 30-day price history."""
    import random
    from knowledge_base.seed_data import _load_products
    product = next((p for p in _load_products() if p["id"] == sku), None)
    if not product:
        return {"error": "Not found"}
    base = product["price"]
    rng = random.Random(hash(sku))
    history = []
    for day in range(days, 0, -1):
        fluctuation = rng.uniform(-0.05, 0.05)
        history.append({
            "days_ago": day,
            "price": round(base * (1 + fluctuation), 2),
        })
    lowest = min(h["price"] for h in history)
    return {
        "sku": sku,
        "current_price": product.get("sale_price") or base,
        "30_day_low": lowest,
        "30_day_high": max(h["price"] for h in history),
        "price_trend": "decreasing" if history[-1]["price"] < history[0]["price"] else "stable",
        "history": history,
    }


def apply_loyalty_points(user_id: str, points_to_redeem: int) -> Dict[str, Any]:
    # Mock: 100 points = $1
    discount = round(points_to_redeem / 100, 2)
    return {
        "user_id": user_id,
        "points_redeemed": points_to_redeem,
        "discount_applied": discount,
        "remaining_points": max(0, 1250 - points_to_redeem),
    }
