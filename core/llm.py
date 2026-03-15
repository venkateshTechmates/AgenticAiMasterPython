"""
Thin wrapper around the Anthropic Python SDK.

Provides:
- `get_llm_client()` — returns a configured Anthropic client
- `complete()` — single-call text completion
- `stream_complete()` — async token streaming
- `get_model()` — returns model name for a given role
"""
from __future__ import annotations

import asyncio
from typing import AsyncIterator, List, Optional

import anthropic

from config.settings import settings

# ── Client singleton ──────────────────────────────────────────────────────────

_client: Optional[anthropic.AsyncAnthropic] = None


def get_llm_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    return _client


def get_model(role: str = "agent") -> str:
    """Return model name based on role.

    role="orchestrator"  → orchestrator_model (claude-sonnet-4-5)
    role="agent"         → agent_model        (claude-haiku-4-5)
    """
    if role == "orchestrator":
        return settings.orchestrator_model
    return settings.agent_model


# ── Completion helpers ────────────────────────────────────────────────────────

async def complete(
    system: str,
    messages: List[dict],
    model: Optional[str] = None,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> str:
    """Non-streaming completion. Returns the full text response."""
    client = get_llm_client()
    _model = model or get_model("agent")
    response = await client.messages.create(
        model=_model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system,
        messages=messages,
    )
    return response.content[0].text


async def stream_complete(
    system: str,
    messages: List[dict],
    model: Optional[str] = None,
    max_tokens: int = 2048,
    temperature: float = 0.3,
) -> AsyncIterator[str]:
    """Async generator that yields text delta tokens as they arrive."""
    client = get_llm_client()
    _model = model or get_model("orchestrator")
    async with client.messages.stream(
        model=_model,
        max_tokens=max_tokens,
        temperature=temperature,
        system=system,
        messages=messages,
    ) as stream:
        async for text in stream.text_stream:
            yield text


async def complete_json(
    system: str,
    messages: List[dict],
    model: Optional[str] = None,
    max_tokens: int = 1024,
) -> str:
    """Completion that instructs the model to respond in valid JSON."""
    json_system = (
        system
        + "\n\nIMPORTANT: Respond with valid JSON only. No markdown fences or prose."
    )
    return await complete(
        system=json_system,
        messages=messages,
        model=model,
        max_tokens=max_tokens,
        temperature=0.0,
    )
