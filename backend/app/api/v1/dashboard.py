"""Dashboard API endpoints.

GET /api/v1/dashboard/counts
    Row counts for all six entities (Phase 3 — unchanged).

GET /api/v1/dashboard/kpis?period=30d
    Full KPI payload including Bereket Skoru (Phase 4).

GET /api/v1/dashboard/summary?period=30d
    Streams an AI-generated Turkish business summary via Server-Sent Events
    (Phase 4). Rate-limited to 10 requests/minute per IP.

GET /api/v1/dashboard/bundle-recommendations?limit=3
    Top N bundle recommendations from basket analysis + categorical fallback
    (Phase 18).

POST /api/v1/dashboard/bundle-content
    SSE stream: AI-generated Turkish bundle name and description (Phase 18).
    Rate-limited to 10 requests/minute per IP.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator
from typing import Literal

import structlog
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pydantic import BaseModel

from app.ai.client import stream_gemini
from app.ai.prompts.ana_panel_summary import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
    period_to_label,
)
from app.ai.prompts.bundle_content import (
    DEFAULT_MAX_TOKENS as BUNDLE_MAX_TOKENS,
    DEFAULT_TEMPERATURE as BUNDLE_TEMP,
    build_prompt as build_bundle_prompt,
)
from app.ai.prompts.insight_engine import (
    DEFAULT_MAX_TOKENS as INSIGHT_MAX_TOKENS,
    DEFAULT_TEMPERATURE as INSIGHT_TEMP,
    build_prompt as build_insight_prompt,
)
from app.db.models.competitor_product import CompetitorProduct
from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.db.models.review import Review
from app.db.session import get_db
from app.schemas.ana_panel import DashboardKPIs
from app.schemas.bundle import BundleRecommendationList
from app.schemas.dashboard import DashboardCounts
from app.services.active_profile import CurrentProfileId
from app.services.ana_panel import build_kpis
from app.services.bundle_engine import compute_bundle_recommendations
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.insight_engine import gather_insight_signals
from app.services.sse_errors import SSEErrorCode

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# ---------------------------------------------------------------------------
# Helpers shared across routes
# ---------------------------------------------------------------------------


async def _count(db: AsyncSession, model: type) -> int:
    result = await db.execute(select(func.count()).select_from(model))
    return result.scalar_one()


async def _count_profile(db: AsyncSession, model: type, profile_id: int) -> int:
    result = await db.execute(
        select(func.count()).select_from(model).where(model.business_profile_id == profile_id)
    )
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
    ciro_tl = kpis.total_revenue_cents / 100.0
    period_label = period_to_label(kpis.period)

    user_content = build_prompt(
        ciro=ciro_tl,
        iade_orani=kpis.return_rate,
        kritik_stok=kpis.critical_stock_count,
        nakit_omru=kpis.nakit_omru_gun,
        period_label=period_label,
    )

    messages: list[dict] = [{"role": "user", "content": user_content}]

    prompt_tokens = 0
    completion_tokens = 0

    try:
        async for delta, usage in stream_gemini(
            messages,
            max_output_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
        ):
            if delta is not None:
                yield _sse({"delta": delta})
            if usage is not None:
                prompt_tokens = usage["prompt_tokens"]
                completion_tokens = usage["completion_tokens"]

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
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("/counts", response_model=DashboardCounts)
async def get_dashboard_counts(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> DashboardCounts:
    """Return row counts for all six entities in a single response.

    Six cheap COUNT(*) queries — acceptable at demo scale (under 2k total rows).
    """
    # OrderItem has no business_profile_id — join through Order
    order_items_result = await db.execute(
        select(func.count())
        .select_from(OrderItem)
        .join(Order, OrderItem.order_id == Order.id)
        .where(Order.business_profile_id == profile_id)
    )
    order_items_count = order_items_result.scalar_one()

    return DashboardCounts(
        products=await _count_profile(db, Product, profile_id),
        orders=await _count_profile(db, Order, profile_id),
        order_items=order_items_count,
        returns=await _count_profile(db, ReturnItem, profile_id),
        reviews=await _count_profile(db, Review, profile_id),
        competitors=await _count_profile(db, CompetitorProduct, profile_id),
    )


@router.get("/kpis", response_model=DashboardKPIs)
async def get_dashboard_kpis(
    profile_id: CurrentProfileId,
    period: Literal["7d", "30d", "all"] = "30d",
    db: AsyncSession = Depends(get_db),
) -> DashboardKPIs:
    """Return full KPI payload including the Bereket Skoru.

    Query param ``period`` accepts ``7d``, ``30d``, or ``all`` (default ``30d``).
    No rate limiting — read-only, cheap aggregation.
    """
    return await build_kpis(db, period, profile_id)


@router.get("/summary")
@limiter.limit("10/minute")
async def get_dashboard_summary(
    request: Request,  # noqa: ARG001 — required by slowapi for IP key extraction
    profile_id: CurrentProfileId,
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
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_exceeded_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    kpis = await build_kpis(db, period, profile_id)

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


# ---------------------------------------------------------------------------
# Insight Engine — cross-module strategic insight (replaces /summary in UI)
# ---------------------------------------------------------------------------


async def _stream_insight(
    signals,  # InsightSignals — typed loosely to keep import surface small
    request_start: float,
) -> AsyncGenerator[str, None]:
    """Yield SSE frames for the Bereket Insight Engine.

    Wire format identical to ``_stream_summary`` — same frame shapes so the
    frontend SSE parser does not need any changes.
    """
    user_content = build_insight_prompt(
        cashflow_danger_date=signals.cashflow_danger_date,
        cashflow_days_until_danger=signals.cashflow_days_until_danger,
        top_stockout_product=signals.top_stockout_product,
        top_stockout_severity=signals.top_stockout_severity,
        top_stockout_days=signals.top_stockout_days,
        top_idle_product=signals.top_idle_product,
        top_idle_locked_tl=signals.top_idle_locked_tl,
        competitor_product_name=signals.competitor_product_name,
        competitor_price_gap_pct=signals.competitor_price_gap_pct,
    )

    messages: list[dict] = [{"role": "user", "content": user_content}]

    prompt_tokens = 0
    completion_tokens = 0

    try:
        async for delta, usage in stream_gemini(
            messages,
            max_output_tokens=INSIGHT_MAX_TOKENS,
            temperature=INSIGHT_TEMP,
        ):
            if delta is not None:
                yield _sse({"delta": delta})
            if usage is not None:
                prompt_tokens = usage["prompt_tokens"]
                completion_tokens = usage["completion_tokens"]

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "ana_panel.insight.request",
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
            "ana_panel.insight.request",
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/insight")
@limiter.limit("10/minute")
async def get_dashboard_insight(
    request: Request,  # noqa: ARG001 — required by slowapi for IP key extraction
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream the Bereket Insight Engine output via Server-Sent Events.

    Combines cashflow, stockout, idle-capital and competitor signals into a
    single 2-sentence strategic insight. Same SSE frame shape as ``/summary``.
    """
    request_start = time.monotonic()

    try:
        await ensure_budget()
    except BudgetExceededError:
        log.warning(
            "ana_panel.insight.request",
            latency_ms=0,
            outcome="budget_exceeded",
        )

        async def _budget_exceeded_stream() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_exceeded_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    signals = await gather_insight_signals(db, profile_id)

    log.info(
        "ana_panel.insight.start",
        has_cashflow_signal=signals.cashflow_danger_date is not None,
        has_stockout_signal=signals.top_stockout_product is not None,
        has_idle_signal=signals.top_idle_product is not None,
        has_competitor_signal=signals.competitor_product_name is not None,
        outcome="starting",
    )

    return StreamingResponse(
        _stream_insight(signals, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Phase 18 — Akıllı Bundle Motoru
# ---------------------------------------------------------------------------


@router.get("/bundle-recommendations", response_model=BundleRecommendationList)
async def get_bundle_recommendations(
    profile_id: CurrentProfileId,
    limit: int = Query(3, ge=1, le=10),
    db: AsyncSession = Depends(get_db),
) -> BundleRecommendationList:
    """Return top N bundle recommendations from basket analysis + categorical fallback."""
    return await compute_bundle_recommendations(db, top_n=limit, profile_id=profile_id)


async def _stream_bundle_content(
    product_names: list[str],
    avg_bundle_value_cents: int,
    suggested_discount_pct: int,
    request_start: float,
) -> AsyncGenerator[str, None]:
    """Yield SSE frames for the AI-generated bundle name and description.

    Wire format (identical to other SSE endpoints):
    - ``{"delta": "..."}`` — one token chunk
    - ``{"done": true, "usage": {...}}`` — stream terminator
    - ``{"error": "..."}`` — mid-stream error
    """
    messages = build_bundle_prompt(
        product_names=product_names,
        avg_bundle_value_cents=avg_bundle_value_cents,
        suggested_discount_pct=suggested_discount_pct,
    )

    prompt_tokens = 0
    completion_tokens = 0

    try:
        async for delta, usage in stream_gemini(
            messages,
            max_output_tokens=BUNDLE_MAX_TOKENS,
            temperature=BUNDLE_TEMP,
        ):
            if delta is not None:
                yield _sse({"delta": delta})
            if usage is not None:
                prompt_tokens = usage["prompt_tokens"]
                completion_tokens = usage["completion_tokens"]

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "bundle_content.request",
            product_count=len(product_names),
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
            "bundle_content.request",
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Paket içeriği yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


class BundleContentRequest(BaseModel):
    product_ids: list[int]


@router.post("/bundle-content")
@limiter.limit("10/minute")
async def get_bundle_content(
    request: Request,  # noqa: ARG001 — required by slowapi for IP key extraction
    body: BundleContentRequest,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE: AI-generated Turkish bundle name + description for given product IDs."""
    request_start = time.monotonic()

    try:
        await ensure_budget()
    except BudgetExceededError:
        log.warning(
            "bundle_content.request",
            latency_ms=0,
            outcome="budget_exceeded",
        )

        async def _budget_exceeded_stream() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_exceeded_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    if not body.product_ids:
        async def _empty_stream() -> AsyncGenerator[str, None]:
            yield _sse({"error": "En az bir ürün ID'si gereklidir.", "code": SSEErrorCode.VALIDATION_ERROR})
            yield _sse({"done": True})

        return StreamingResponse(
            _empty_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    products_result = await db.execute(
        select(Product).where(
            Product.id.in_(body.product_ids),
            Product.business_profile_id == profile_id,
        )
    )
    products = list(products_result.scalars().all())

    product_names = [p.name for p in products]
    avg_bundle_value_cents = sum(int(p.price_cents) for p in products)
    # Use a mid-range discount for the prompt since we have no pre-computed rec
    suggested_discount_pct = 10

    return StreamingResponse(
        _stream_bundle_content(
            product_names=product_names,
            avg_bundle_value_cents=avg_bundle_value_cents,
            suggested_discount_pct=suggested_discount_pct,
            request_start=request_start,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
