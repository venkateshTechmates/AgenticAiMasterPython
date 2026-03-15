"""Feedback collection endpoint."""
from __future__ import annotations

import logging
from typing import Any, Dict

from fastapi import APIRouter

from core.models import FeedbackRequest

router = APIRouter(prefix="/v1", tags=["Feedback"])
logger = logging.getLogger(__name__)


@router.post("/feedback", status_code=202)
async def submit_feedback(feedback: FeedbackRequest) -> Dict[str, Any]:
    """
    Accept user feedback for a message.
    In production: write to feedback DB and trigger RLHF pipeline.
    """
    logger.info(
        "Feedback received: message_id=%s rating=%s helpful=%s",
        feedback.message_id,
        feedback.rating,
        feedback.helpful,
    )
    return {
        "status": "accepted",
        "message_id": feedback.message_id,
        "message": "Thank you for your feedback — it helps us improve!",
    }
