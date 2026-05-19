"""Strateji Odası — chat v2 with Groq tool calling.

Mirrors /api/v1/chat in request shape and SSE wire format, but adds two
tools (``get_product_performance``, ``get_cashflow_status``) that let
the LLM pull live DB data instead of guessing.

SSE frame types (unchanged from the Groq build):
  - ``{"delta": "..."}`` — token chunk
  - ``{"tool_call": {"id": ..., "name": ..., "args": {...}, "label": "..."}}``
  - ``{"tool_result": {"id": ..., "preview": "..."}}``
  - ``{"done": true, "usage": {...}}`` — terminator
  - ``{"error": "..."}`` — mid-stream error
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

from app.ai.chat_tools import (
    TOOL_DEFINITIONS,
    TOOL_LABEL_TR,
    execute_tool_call,
    short_preview,
)
from app.ai.client import get_groq_client
from app.ai.prompts.strateji_sohbet import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_system_prompt,
)
from app.config import get_settings
from app.db.session import get_db
from app.services.active_profile import CurrentProfileId
from app.services.business_context import build_business_context
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/chat/v2", tags=["chat-v2"])


# ---------------------------------------------------------------------------
# Request models (identical shape to v1 for client reuse)
# ---------------------------------------------------------------------------


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Streaming generator
# ---------------------------------------------------------------------------


async def _stream_groq_with_tools(
    db: AsyncSession,
    profile_id: int,
    messages: list[dict],
    request_start: float,
) -> AsyncGenerator[str, None]:
    """Two-pass: Pass 1 (non-streaming) detects tools, Pass 2 (streaming) answers."""
    client = get_groq_client()
    settings = get_settings()

    total_prompt_tokens = 0
    total_completion_tokens = 0

    try:
        # ── Pass 1 — tool detection (non-streaming) ──────────────────────────
        response = await client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            max_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
        )

        msg = response.choices[0].message
        tool_calls_made: list[tuple[str, str, str]] = []

        if msg.tool_calls:
            for tc in msg.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                label = TOOL_LABEL_TR.get(tc.function.name, tc.function.name)
                yield _sse({
                    "tool_call": {
                        "id": tc.id,
                        "name": tc.function.name,
                        "args": args,
                        "label": label,
                    }
                })
                tool_result_json = await execute_tool_call(
                    db, profile_id, tc.function.name, args
                )
                tool_calls_made.append((tc.id, tc.function.name, tool_result_json))
                yield _sse({
                    "tool_result": {
                        "id": tc.id,
                        "preview": short_preview(tc.function.name, tool_result_json),
                    }
                })
        elif msg.content:
            yield _sse({"delta": msg.content})

        usage = getattr(response, "usage", None)
        if usage:
            total_prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
            total_completion_tokens += getattr(usage, "completion_tokens", 0) or 0

        if not tool_calls_made:
            yield _sse({
                "done": True,
                "usage": {
                    "prompt_tokens": total_prompt_tokens,
                    "completion_tokens": total_completion_tokens,
                },
            })
            await record_usage(total_prompt_tokens, total_completion_tokens)
            log.info(
                "chat_v2.request",
                tools_used=0,
                latency_ms=int((time.monotonic() - request_start) * 1000),
                outcome="ok_no_tools",
            )
            return

        # ── Pass 2 — feed tool results back, stream final answer ─────────────
        messages_with_results = list(messages)
        messages_with_results.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments,
                    },
                }
                for tc in (msg.tool_calls or [])
            ],
        })
        for tool_id, tool_name, tool_result_json in tool_calls_made:
            messages_with_results.append({
                "role": "tool",
                "tool_call_id": tool_id,
                "content": tool_result_json,
            })

        final_stream = await client.chat.completions.create(
            model=settings.groq_model,
            messages=messages_with_results,
            max_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
            stream=True,
        )

        async for chunk in final_stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield _sse({"delta": delta})
            x_groq = getattr(chunk, "x_groq", None)
            usage = getattr(x_groq, "usage", None) if x_groq is not None else None
            if usage is not None:
                total_prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
                total_completion_tokens += getattr(usage, "completion_tokens", 0) or 0

        yield _sse({
            "done": True,
            "usage": {
                "prompt_tokens": total_prompt_tokens,
                "completion_tokens": total_completion_tokens,
            },
        })
        await record_usage(total_prompt_tokens, total_completion_tokens)
        log.info(
            "chat_v2.request",
            tools_used=len(tool_calls_made),
            tool_names=[name for _id, name, _r in tool_calls_made],
            latency_ms=int((time.monotonic() - request_start) * 1000),
            outcome="ok_with_tools",
        )

    except BudgetExceededError:
        yield _sse({"error": "Günlük AI limitine ulaşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
        yield _sse({"done": True})
    except Exception as exc:  # noqa: BLE001
        log.error(
            "chat_v2.request",
            latency_ms=int((time.monotonic() - request_start) * 1000),
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({
            "error": "Yanıt yarıda kesildi. Tekrar deneyin.",
            "code": SSEErrorCode.UPSTREAM_ERROR,
        })
        yield _sse({"done": True})


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------


@router.post("")
@limiter.limit("30/minute")
async def post_chat_v2(
    request: Request,  # noqa: ARG001 — required by slowapi
    payload: ChatRequest,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a tool-aware Groq response via Server-Sent Events.

    Same request shape and rate-limit as ``/api/v1/chat``. The SSE wire
    adds two additive frame types — ``tool_call`` and ``tool_result`` —
    that the v1 frontend safely ignores.
    """
    request_start = time.monotonic()

    if payload.messages[-1].role != "user":
        return JSONResponse(
            status_code=400,
            content={"detail": "Mesaj formatı geçersiz: son mesaj kullanıcıya ait olmalıdır."},
        )

    try:
        await ensure_budget()
    except BudgetExceededError as exc:
        log.warning("chat_v2.request", outcome="budget_exceeded")
        return JSONResponse(status_code=503, content={"detail": exc.detail})

    context = await build_business_context(db, profile_id)
    system_content = build_system_prompt(context.text)

    chat_messages: list[dict] = [{"role": "system", "content": system_content}]
    for msg in payload.messages:
        chat_messages.append({"role": msg.role, "content": msg.content})

    log.info(
        "chat_v2.request.start",
        messages_count=len(payload.messages),
        outcome="starting",
    )

    headers = {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }

    return StreamingResponse(
        _stream_groq_with_tools(db, profile_id, chat_messages, request_start),
        media_type="text/event-stream",
        headers=headers,
    )
