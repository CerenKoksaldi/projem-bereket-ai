"""Dashboard API endpoints.

GET /api/v1/dashboard/counts
    Row counts for all six entities (Phase 3 — unchanged).

GET /api/v1/dashboard/kpis?period=30d
    Full KPI payload including Bereket Skoru (Phase 4).

GET /api/v1/dashboard/summary?period=30d
    Streams an AI-generated Turkish business summary via Server-Sent Events
    (Phase 4). Rate-limited to 10 requests/minute per IP.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator
from typing import Literal

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import get_groq_client
from app.ai.prompts.ana_panel_summary import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
    period_to_label,
)
from app.config import get_settings
from app.db.models.competitor_product import CompetitorProduct
from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.db.models.review import Review
from app.db.session import get_db
from app.schemas.ana_panel import DashboardKPIs
from app.schemas.dashboard import DashboardCounts
from app.services.ana_panel import build_kpis
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# ---------------------------------------------------------------------------
# Helpers shared across routes
# ---------------------------------------------------------------------------


async def _count(db: AsyncSession, model: type) -> int:
    result = await db.execute(select(func.count()).select_from(model))
    return result.scalar_one()


def _sse(payload: dict) -> str:
    """Format a dict as a single SSE ``data:`` frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Streaming summary generator
# ---------------------------------------------------------------------------


async def _stream_summary(
    kpis: DashboardKPIs,
    request_start: float,
) -> AsyncGenerator[str, None]:
    """Yield SSE frames for the Ana Panel AI summary.

    Wire format (identical to /api/v1/chat):
    - ``{"delta": "..."}`` — one token chunk
    - ``{"done": true, "usage": {...}}`` — stream terminator
    - ``{"error": "..."}`` — mid-stream error
    """
    settings = get_settings()
    client = get_groq_client()

    ciro_tl = kpis.total_revenue_cents / 100.0
    period_label = period_to_label(kpis.period)

    user_content = build_prompt(
        ciro=ciro_tl,
        iade_orani=kpis.return_rate,
        kritik_stok=kpis.critical_stock_count,
        nakit_omru=kpis.nakit_omru_gun,
        period_label=period_label,
    )

    groq_messages: list[dict] = [{"role": "user", "content": user_content}]

    prompt_tokens = 0
    completion_tokens = 0

    try:
        stream = await client.chat.completions.create(
            model=settings.groq_model,
            messages=groq_messages,  # type: ignore[arg-type]
            max_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
            stream=True,
        )

        async for chunk in stream:
            delta_content: str | None = None
            if chunk.choices:
                delta_content = chunk.choices[0].delta.content  # type: ignore[union-attr]

            if delta_content is not None:
                yield _sse({"delta": delta_content})

            # Usage lands on the final chunk via chunk.x_groq.usage
            if chunk.x_groq is not None and chunk.x_groq.usage is not None:
                prompt_tokens = chunk.x_groq.usage.prompt_tokens or 0
                completion_tokens = chunk.x_groq.usage.completion_tokens or 0

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "ana_panel.summary.request",
            period=kpis.period,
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

        await record_usage(prompt_tokens, completion_tokens)

    except Exception as exc:  # noqa: BLE001 — broad catch required for mid-stream errors
        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.error(
            "ana_panel.summary.request",
            period=kpis.period,
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin."})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/counts", response_model=DashboardCounts)
async def get_dashboard_counts(
    db: AsyncSession = Depends(get_db),
) -> DashboardCounts:
    """Return row counts for all six entities in a single response.

    Six cheap COUNT(*) queries — acceptable at demo scale (under 2k total rows).
    """
    return DashboardCounts(
        products=await _count(db, Product),
        orders=await _count(db, Order),
        order_items=await _count(db, OrderItem),
        returns=await _count(db, ReturnItem),
        reviews=await _count(db, Review),
        competitors=await _count(db, CompetitorProduct),
    )


@router.get("/kpis", response_model=DashboardKPIs)
async def get_dashboard_kpis(
    period: Literal["7d", "30d", "all"] = "30d",
    db: AsyncSession = Depends(get_db),
) -> DashboardKPIs:
    """Return full KPI payload including the Bereket Skoru.

    Query param ``period`` accepts ``7d``, ``30d``, or ``all`` (default ``30d``).
    No rate limiting — read-only, cheap aggregation.
    """
    return await build_kpis(db, period)


@router.get("/summary")
@limiter.limit("10/minute")
async def get_dashboard_summary(
    request: Request,  # noqa: ARG001 — required by slowapi for IP key extraction
    period: Literal["7d", "30d", "all"] = "30d",
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream an AI-generated Turkish business summary via Server-Sent Events.

    Calls ``build_kpis()`` to get the numbers, then streams a 3–4 sentence
    summary from Groq. Rate-limited to 10 requests/minute per IP because this
    endpoint auto-fires on Ana Panel page load.

    Returns ``text/event-stream`` with frames:
    - ``{"delta": "..."}`` — one or more token chunks
    - ``{"done": true, "usage": {...}}`` — stream terminator
    - ``{"error": "..."}`` — mid-stream error (if Groq raises after 200 is sent)
    """
    request_start = time.monotonic()

    # Daily budget check — before any Groq call
    try:
        await ensure_budget()
    except BudgetExceededError:
        log.warning(
            "ana_panel.summary.request",
            period=period,
            latency_ms=0,
            outcome="budget_exceeded",
        )

        async def _budget_exceeded_stream() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı."})

        return StreamingResponse(
            _budget_exceeded_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    kpis = await build_kpis(db, period)

    log.info(
        "ana_panel.summary.start",
        period=period,
        order_count=kpis.order_count,
        genel_skor=kpis.bereket.genel,
        outcome="starting",
    )

    return StreamingResponse(
        _stream_summary(kpis, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
