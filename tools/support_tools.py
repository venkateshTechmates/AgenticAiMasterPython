"""Support Agent tools — ticket management, account flags, escalation."""
from __future__ import annotations

import time
from typing import Any, Dict, Optional
from uuid import uuid4


def create_support_ticket(
    user_id: str,
    subject: str,
    description: str,
    priority: str = "medium",
    category: str = "general",
) -> Dict[str, Any]:
    ticket_id = f"TKT-{uuid4().hex[:8].upper()}"
    return {
        "ticket_id": ticket_id,
        "user_id": user_id,
        "subject": subject,
        "description": description,
        "priority": priority,
        "category": category,
        "status": "open",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "estimated_response": "Within 24 hours" if priority != "urgent" else "Within 2 hours",
    }


def get_ticket_status(ticket_id: str) -> Dict[str, Any]:
    # Mock: return a plausible status
    return {
        "ticket_id": ticket_id,
        "status": "in_progress",
        "last_updated": "2026-02-23T15:30:00Z",
        "assigned_to": "Support Agent Alex",
        "estimated_resolution": "2026-02-25T17:00:00Z",
        "notes": "Agent is reviewing your case and will respond within 24 hours.",
    }


def reset_account_flag(user_id: str, flag_type: str) -> Dict[str, Any]:
    return {
        "user_id": user_id,
        "flag_type": flag_type,
        "status": "cleared",
        "message": f"The {flag_type} flag has been cleared from your account.",
    }


def send_notification(user_id: str, channel: str, message: str) -> Dict[str, Any]:
    return {
        "user_id": user_id,
        "channel": channel,
        "status": "sent",
        "message_preview": message[:100],
    }


def escalate_to_human(
    session_id: str,
    user_id: str,
    reason: str,
    conversation_summary: str,
) -> Dict[str, Any]:
    return {
        "escalation_id": f"ESC-{uuid4().hex[:8].upper()}",
        "session_id": session_id,
        "user_id": user_id,
        "reason": reason,
        "status": "queued",
        "estimated_wait_minutes": 5,
        "message": "You've been connected to a human agent queue. Estimated wait: ~5 minutes. "
                   "Your conversation history has been shared with the agent.",
    }
