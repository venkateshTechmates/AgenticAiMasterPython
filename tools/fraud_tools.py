"""Fraud Detection Agent tools — risk scoring, flagging, account protection."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional


def score_transaction_risk(
    order_id: str,
    user_id: str,
    amount: float,
    payment_method: str,
    device_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Mock fraud risk scorer.
    In production: calls ML ensemble (XGBoost + neural net) in <200ms.
    """
    # Deterministic mock score based on amount thresholds
    if amount > 1500:
        risk_score = 0.72
        risk_level = "high"
        signals = ["high_value_transaction", "new_device"]
    elif amount > 500:
        risk_score = 0.35
        risk_level = "medium"
        signals = ["above_avg_transaction"]
    else:
        risk_score = 0.08
        risk_level = "low"
        signals = []

    return {
        "order_id": order_id,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "signals": signals,
        "recommended_action": (
            "block_for_review" if risk_level == "high"
            else "approve" if risk_level == "low"
            else "step_up_auth"
        ),
        "model_version": "fraud_v3.2",
        "latency_ms": 18,
    }


def flag_order_for_review(order_id: str, reason: str, risk_score: float) -> Dict[str, Any]:
    return {
        "order_id": order_id,
        "flag_status": "flagged",
        "reason": reason,
        "risk_score": risk_score,
        "review_queue": "fraud_review_team",
        "auto_hold": True,
        "message": f"Order {order_id} has been placed on hold pending manual review.",
    }


def block_account_flag(user_id: str, reason: str) -> Dict[str, Any]:
    return {
        "user_id": user_id,
        "action": "account_flagged",
        "reason": reason,
        "status": "active_review",
        "message": "Account has been flagged for security review. User will be notified.",
    }


def get_fraud_history(user_id: str) -> Dict[str, Any]:
    return {
        "user_id": user_id,
        "total_orders_reviewed": 3,
        "fraud_incidents": 0,
        "last_review_date": "2025-12-01",
        "account_risk_tier": "low",
        "notes": "No historical fraud indicators on this account.",
    }
