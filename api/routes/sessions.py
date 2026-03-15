"""Session management endpoints."""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException

from core.session import session_store

router = APIRouter(prefix="/v1/sessions", tags=["Sessions"])


@router.get("/{session_id}")
async def get_session(session_id: str) -> Dict[str, Any]:
    session = await session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found or expired")
    # Strip internal fields; return safe subset
    return {
        "session_id": session_id,
        "user_id": session.get("user_id"),
        "message_count": len(session.get("messages", [])),
        "context": session.get("context", {}),
        "created_at": session.get("created_at"),
        "last_activity": session.get("last_activity"),
    }


@router.delete("/{session_id}", status_code=204)
async def delete_session(session_id: str) -> None:
    if not await session_store.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    await session_store.delete_session(session_id)


@router.patch("/{session_id}")
async def update_session_context(
    session_id: str,
    updates: Dict[str, Any],
) -> Dict[str, Any]:
    if not await session_store.session_exists(session_id):
        raise HTTPException(status_code=404, detail="Session not found")
    for key, value in updates.items():
        await session_store.update_context(session_id, key, value)
    ctx = await session_store.get_context(session_id)
    return {"session_id": session_id, "context": ctx}
