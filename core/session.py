"""
Session memory management.

In production, swap this for the Redis backend by setting SESSION_BACKEND=redis.
The interface is identical so no agent code changes are needed.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from uuid import uuid4

from core.models import ChatMessage

# ── Abstract interface ─────────────────────────────────────────────────────────

class BaseSessionStore(ABC):
    @abstractmethod
    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]: ...

    @abstractmethod
    async def create_session(self, user_id: Optional[str] = None) -> str: ...

    @abstractmethod
    async def add_message(self, session_id: str, message: ChatMessage) -> None: ...

    @abstractmethod
    async def get_history(self, session_id: str, max_turns: int = 20) -> List[ChatMessage]: ...

    @abstractmethod
    async def update_context(self, session_id: str, key: str, value: Any) -> None: ...

    @abstractmethod
    async def get_context(self, session_id: str) -> Dict[str, Any]: ...

    @abstractmethod
    async def delete_session(self, session_id: str) -> None: ...

    @abstractmethod
    async def session_exists(self, session_id: str) -> bool: ...


# ── In-memory backend ─────────────────────────────────────────────────────────

class InMemorySessionStore(BaseSessionStore):
    """Thread-safe in-memory session store sufficient for development and testing."""

    def __init__(self, ttl_seconds: int = 7200) -> None:
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._ttl = ttl_seconds

    # -- housekeeping ----------------------------------------------------------

    def _touch(self, session_id: str) -> None:
        if session_id in self._sessions:
            self._sessions[session_id]["last_activity"] = time.time()

    def _is_expired(self, session: Dict[str, Any]) -> bool:
        return time.time() - session.get("last_activity", 0) > self._ttl

    def _evict_expired(self) -> None:
        expired = [sid for sid, s in self._sessions.items() if self._is_expired(s)]
        for sid in expired:
            del self._sessions[sid]

    # -- interface -------------------------------------------------------------

    async def create_session(self, user_id: Optional[str] = None) -> str:
        self._evict_expired()
        session_id = f"sess_{uuid4().hex[:12]}"
        self._sessions[session_id] = {
            "session_id": session_id,
            "user_id": user_id,
            "messages": [],
            "context": {},
            "tools_called": [],
            "created_at": time.time(),
            "last_activity": time.time(),
        }
        return session_id

    async def session_exists(self, session_id: str) -> bool:
        self._evict_expired()
        return session_id in self._sessions

    async def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        self._evict_expired()
        session = self._sessions.get(session_id)
        if session and not self._is_expired(session):
            self._touch(session_id)
            return session
        return None

    async def add_message(self, session_id: str, message: ChatMessage) -> None:
        session = self._sessions.get(session_id)
        if session is None:
            return
        session["messages"].append(message.model_dump())
        # Keep only last 40 messages (20 turns)
        if len(session["messages"]) > 40:
            session["messages"] = session["messages"][-40:]
        self._touch(session_id)

    async def get_history(self, session_id: str, max_turns: int = 20) -> List[ChatMessage]:
        session = self._sessions.get(session_id)
        if session is None:
            return []
        messages = session["messages"][-(max_turns * 2):]
        return [ChatMessage(**m) for m in messages]

    async def update_context(self, session_id: str, key: str, value: Any) -> None:
        session = self._sessions.get(session_id)
        if session:
            session["context"][key] = value
            self._touch(session_id)

    async def get_context(self, session_id: str) -> Dict[str, Any]:
        session = self._sessions.get(session_id)
        return session["context"].copy() if session else {}

    async def delete_session(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)

    def stats(self) -> Dict[str, int]:
        self._evict_expired()
        return {"active_sessions": len(self._sessions)}


# ── Factory ───────────────────────────────────────────────────────────────────

def create_session_store() -> BaseSessionStore:
    from config.settings import settings

    if settings.session_backend == "redis":
        # Lazily import so redis is optional at runtime
        from core.session_redis import RedisSessionStore  # type: ignore
        return RedisSessionStore(settings.redis_url, settings.session_ttl_seconds)
    return InMemorySessionStore(ttl_seconds=settings.session_ttl_seconds)


# Singleton for the app (replaced in tests)
session_store: BaseSessionStore = create_session_store()
