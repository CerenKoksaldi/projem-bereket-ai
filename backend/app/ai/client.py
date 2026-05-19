"""Shared Groq async client."""
from __future__ import annotations

from collections.abc import AsyncIterator

import structlog
from groq import AsyncGroq

from app.config import get_settings

log = structlog.get_logger()

_client: AsyncGroq | None = None


def get_groq_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=get_settings().groq_api_key)
    return _client


def reset_client() -> None:
    """Test isolation helper."""
    global _client
    _client = None


async def stream_gemini(
    messages: list[dict],
    *,
    max_output_tokens: int,
    temperature: float,
) -> AsyncIterator[tuple[str | None, dict | None]]:
    """Groq streaming — arayüz `stream_gemini` adıyla korunuyor,
    çağıran 10+ dosyaya dokunmak gerekmiyor."""
    client = get_groq_client()
    settings = get_settings()

    stream = await client.chat.completions.create(
        model=settings.groq_model,
        messages=messages,
        max_tokens=max_output_tokens,
        temperature=temperature,
        stream=True,
    )

    prompt_tokens = 0
    completion_tokens = 0

    async for chunk in stream:
        delta = chunk.choices[0].delta.content if chunk.choices else None
        if delta:
            yield delta, None
        x_groq = getattr(chunk, "x_groq", None)
        usage = getattr(x_groq, "usage", None) if x_groq is not None else None
        if usage is not None:
            prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
            completion_tokens = getattr(usage, "completion_tokens", 0) or 0

    yield None, {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}
