"""Order Agent tools — order status, tracking, returns, modifications."""
from __future__ import annotations

from typing import Any, Dict, Optional


def get_order_status(order_id: str, user_id: Optional[str] = None) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_orders
    for order in _load_orders():
        if order["order_id"] == order_id:
            if user_id and order.get("user_id") and order["user_id"] != user_id:
                return {"error": "Access denied — order belongs to a different account"}
            return order
    return {"error": f"Order {order_id} not found"}


def get_recent_orders(user_id: str, limit: int = 5) -> Dict[str, Any]:
    from knowledge_base.seed_data import _load_orders
    orders = [o for o in _load_orders() if o.get("user_id") == user_id]
    orders.sort(key=lambda o: o.get("placed_at", ""), reverse=True)
    return {"user_id": user_id, "orders": orders[:limit], "total": len(orders)}


def get_tracking_info(tracking_number: str, carrier: str) -> Dict[str, Any]:
    """Mock carrier tracking response."""
    # Simulate a delayed in-transit package
    return {
        "tracking_number": tracking_number,
        "carrier": carrier,
        "status": "IN_TRANSIT",
        "events": [
            {"timestamp": "2026-02-24T06:00:00Z", "location": "Denver, CO", "description": "Package delayed - weather event"},
            {"timestamp": "2026-02-22T18:32:00Z", "location": "Denver, CO", "description": "Arrived at sort facility"},
            {"timestamp": "2026-02-21T10:14:00Z", "location": "Chicago, IL", "description": "Departed facility"},
            {"timestamp": "2026-02-19T09:00:00Z", "location": "Seattle, WA", "description": "Picked up by carrier"},
        ],
        "estimated_delivery": "2026-02-27",
        "delay_reason": "Weather-related delay affecting Denver distribution center",
    }


def initiate_return(order_id: str, item_sku: str, reason: str, user_id: str) -> Dict[str, Any]:
    return {
        "return_id": f"RET-{order_id}-001",
        "order_id": order_id,
        "item_sku": item_sku,
        "reason": reason,
        "status": "approved",
        "label_url": f"https://returns.example.com/label/RET-{order_id}-001.pdf",
        "instructions": "Pack the item securely and drop off at any FedEx location within 14 days.",
        "refund_eta_days": 7,
    }


def update_shipping_address(order_id: str, new_address: Dict[str, str]) -> Dict[str, Any]:
    return {
        "order_id": order_id,
        "status": "address_updated",
        "new_address": new_address,
        "message": "Shipping address has been updated. This change applies only if the order has not yet shipped.",
    }


def cancel_order(order_id: str, user_id: str) -> Dict[str, Any]:
    return {
        "order_id": order_id,
        "status": "cancellation_requested",
        "message": "Your cancellation request has been submitted. "
                   "If the order has not entered fulfillment, it will be cancelled and refunded within 2 business days.",
    }
