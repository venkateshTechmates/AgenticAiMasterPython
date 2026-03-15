"""
api/middleware.py — Request middleware

Included in this stub:
- RateLimitMiddleware   – tier-based in-memory token bucket (no Redis needed)
- LoggingMiddleware     – structured request / response logging
- AuthMiddleware        – JWT validation stub (passthrough when no key is set)

Wire up in main.py:
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(LoggingMiddleware)
"""
from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from config.settings import settings

logger = logging.getLogger(__name__)

# ── Tier definitions (requests / 60 s) ────────────────────────────────────────

TIER_LIMITS: dict[str, int] = {
    "free":     10,
    "shopper":  60,
    "merchant": 200,
    "internal": 1_000,   # internal services / admin
}
DEFAULT_TIER = "free"


# ── In-memory token-bucket store ──────────────────────────────────────────────

class _TierBucket:
    """Thread-unsafe but sufficient for single-process dev/test use."""

    def __init__(self, rate: int, window: int = 60):
        self.rate = rate          # max requests per window
        self.window = window      # window length in seconds
        self._hits: list[float] = []

    def is_allowed(self) -> bool:
        now = time.monotonic()
        cutoff = now - self.window
        self._hits = [t for t in self._hits if t > cutoff]
        if len(self._hits) >= self.rate:
            return False
        self._hits.append(now)
        return True


# key → tier → bucket
_buckets: dict[str, dict[str, _TierBucket]] = defaultdict(dict)


def _get_bucket(key: str, tier: str) -> _TierBucket:
    if tier not in _buckets[key]:
        limit = TIER_LIMITS.get(tier, TIER_LIMITS[DEFAULT_TIER])
        _buckets[key][tier] = _TierBucket(rate=limit)
    return _buckets[key][tier]


def _rate_limit_key(request: Request) -> str:
    """Best-effort client identifier."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    client = getattr(request.client, "host", "unknown")
    return client


# ── Middleware classes ─────────────────────────────────────────────────────────

class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Reads API tier from the `X-API-Tier` header (or `Authorization` bearer's
    decoded tier claim in a real impl).  Falls back to 'free'.
    """

    EXEMPT_PATHS = {"/", "/docs", "/redoc", "/openapi.json", "/v1/health"}

    def __init__(self, app: ASGIApp, **kwargs):
        super().__init__(app, **kwargs)
        self.enabled = settings.rate_limit_enabled

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if not self.enabled or request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        tier = request.headers.get("X-API-Tier", DEFAULT_TIER).lower()
        if tier not in TIER_LIMITS:
            tier = DEFAULT_TIER

        key = _rate_limit_key(request)
        bucket = _get_bucket(key, tier)

        if not bucket.is_allowed():
            limit = TIER_LIMITS[tier]
            logger.warning("Rate limit exceeded | client=%s tier=%s limit=%d/min", key, tier, limit)
            return JSONResponse(
                status_code=429,
                content={
                    "error": "rate_limit_exceeded",
                    "message": f"Too many requests. Tier '{tier}' allows {limit} requests/min.",
                    "tier": tier,
                },
                headers={"Retry-After": "60"},
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Tier"] = tier
        response.headers["X-RateLimit-Limit"] = str(TIER_LIMITS[tier])
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Logs method, path, status, and latency for every request."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1_000
        logger.info(
            "%s %s → %d  (%.1f ms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response


class AuthMiddleware(BaseHTTPMiddleware):
    """
    JWT validation stub.

    In production:
      1. Parse the `Authorization: Bearer <token>` header.
      2. Verify with your JWKS endpoint or secret.
      3. Inject `request.state.user_id` and `request.state.tier`.

    This stub simply passes all requests through and sets placeholder state.
    """

    PUBLIC_PATHS = {
        "/",
        "/docs",
        "/redoc",
        "/openapi.json",
        "/v1/health",
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.url.path in self.PUBLIC_PATHS:
            return await call_next(request)

        token = _extract_bearer(request)
        if token:
            # TODO: decode JWT and populate state
            request.state.user_id = "jwt_user_placeholder"
            request.state.tier = "shopper"
        else:
            # Anonymous / API-key mode — still allowed in dev
            request.state.user_id = None
            request.state.tier = DEFAULT_TIER

        return await call_next(request)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_bearer(request: Request) -> str | None:
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None
