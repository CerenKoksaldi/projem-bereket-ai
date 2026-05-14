"""Strateji Odası — SSE-streaming chat endpoint.

POST /api/v1/chat
    Validates the message history, builds the Groq system prompt from live DB
    context, streams tokens via Server-Sent Events (SSE), and records token
    usage against the daily budget.

GET /api/v1/chat/quick-questions
    Returns the three quick-question chip strings for the frontend.

Rate-limit: 30 requests/minute per IP (``slowapi``).
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator
from typing import Literal

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import get_groq_client
from app.ai.prompts.strateji_sohbet import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    QUICK_QUESTIONS,
    build_system_prompt,
)
from app.config import get_settings
from app.db.session import get_db
from app.services.business_context import build_business_context
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/chat", tags=["chat"])


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


class QuickQuestionsResponse(BaseModel):
    items: list[str]


# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------


def _sse(payload: dict) -> str:
    """Format a dict as a single SSE ``data:`` frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Streaming generator
# ---------------------------------------------------------------------------


async def _stream_groq(
    messages: list[dict],
    request_start: float,
    messages_count: int,
) -> AsyncGenerator[str, None]:
    """Async generator that yields SSE frames from a Groq streaming call.

    Emits:
    - ``{"delta": "..."}`` for each non-empty content chunk
    - ``{"done": true, "usage": {...}}`` on stream completion
    - ``{"error": "..."}`` if Groq raises mid-stream (stream already started)
    """
    settings = get_settings()
    client = get_groq_client()

    prompt_tokens = 0
    completion_tokens = 0

    try:
        stream = await client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,  # type: ignore[arg-type]  # list[dict] matches the SDK's TypedDict
            max_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
            stream=True,
        )

        async for chunk in stream:
            # Extract delta content — may be None on the final chunk
            delta_content: str | None = None
            if chunk.choices:
                delta_content = chunk.choices[0].delta.content  # type: ignore[union-attr]

            if delta_content is not None:
                yield _sse({"delta": delta_content})

            # Groq sends usage on the final chunk via chunk.x_groq.usage
            if chunk.x_groq is not None and chunk.x_groq.usage is not None:
                prompt_tokens = chunk.x_groq.usage.prompt_tokens or 0
                completion_tokens = chunk.x_groq.usage.completion_tokens or 0

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "chat.request",
            messages_count=messages_count,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
            outcome="ok",
        )

        yield _sse(
            {
                "done": True,
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                },
            }
        )

        # Record usage after stream completes (non-blocking)
        await record_usage(prompt_tokens, completion_tokens)

    except Exception as exc:  # noqa: BLE001 — deliberate broad catch for mid-stream errors
        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.error(
            "chat.request",
            messages_count=messages_count,
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin."})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/quick-questions", response_model=QuickQuestionsResponse)
async def get_quick_questions() -> QuickQuestionsResponse:
    """Return the three quick-question chip strings for the chat UI.

    No rate limit — cheap, static read.
    """
    return QuickQuestionsResponse(items=QUICK_QUESTIONS)


@router.post("")
@limiter.limit("30/minute")
async def post_chat(
    request: Request,  # required by slowapi for key extraction
    payload: ChatRequest,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a Groq assistant response via Server-Sent Events.

    The full conversation history (capped at 40 messages) is passed in the
    request body.  The last message must be role='user'.

    Returns ``text/event-stream`` with frames:
    - ``{"delta": "..."}`` — one or more token chunks
    - ``{"done": true, "usage": {...}}`` — stream terminator
    - ``{"error": "..."}`` — mid-stream error (if Groq raises after 200 is sent)
    """
    request_start = time.monotonic()

    # Validate: last message must be user
    if payload.messages[-1].role != "user":
        return JSONResponse(
            status_code=400,
            content={"detail": "Mesaj formatı geçersiz: son mesaj kullanıcıya ait olmalıdır."},
        )

    # Daily budget check — before any Groq call
    try:
        await ensure_budget()
    except BudgetExceededError as exc:
        log.warning(
            "chat.request",
            messages_count=len(payload.messages),
            latency_ms=0,
            outcome="budget_exceeded",
        )
        return JSONResponse(
            status_code=503,
            content={"detail": exc.detail},
        )

    # Build business context (from in-process cache or DB)
    context = await build_business_context(db)
    system_content = build_system_prompt(context.text)

    # Assemble the full message list: system + conversation history
    groq_messages: list[dict] = [{"role": "system", "content": system_content}]
    for msg in payload.messages:
        groq_messages.append({"role": msg.role, "content": msg.content})

    log.info(
        "chat.request.start",
        messages_count=len(payload.messages),
        system_prompt_chars=len(system_content),
        cache_key_prefix=context.cache_key[:8],
        outcome="starting",
    )

    headers = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }

    return StreamingResponse(
        _stream_groq(groq_messages, request_start, len(payload.messages)),
        media_type="text/event-stream",
        headers=headers,
    )
