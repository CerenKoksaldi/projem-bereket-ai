"""Finans Merkezi API.

GET /api/v1/finance/overview               — revenue, refunds, COGS, profit, margin, AOV
GET /api/v1/finance/action-plan            — SSE stream of AI-drafted action plan
GET /api/v1/finance/pricing-recommendations — velocity-based pricing suggestions
GET /api/v1/finance/pricing-action         — SSE stream of AI pricing strategy per product
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import stream_gemini
from app.ai.prompts.finans_aksiyon import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.ai.prompts.fiyat_aksiyon import (
    DEFAULT_MAX_TOKENS as PRICING_MAX_TOKENS,
    DEFAULT_TEMPERATURE as PRICING_TEMP,
    build_prompt as build_pricing_prompt,
)
from app.db.session import get_db
from app.schemas.finance import FinanceOverview, IdleCapitalSummary, ProductFinanceBreakdown
from app.schemas.pricing import PricingRecommendationList
from app.services.active_profile import CurrentProfileId
from app.services.finance import (
    compute_finance_overview,
    compute_idle_capital,
    compute_product_finance_breakdown,
)
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode
from app.services.pricing_engine import compute_pricing_recommendations

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/finance", tags=["finance"])


PERIOD_LABELS: dict[str, str] = {
    "7d": "Son 7 Gün",
    "30d": "Son 30 Gün",
    "all": "Tüm Zamanlar",
}


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("/overview", response_model=FinanceOverview)
async def finance_overview(
    profile_id: CurrentProfileId,
    period: str = Query(default="30d", pattern="^(7d|30d|all)$"),
    db: AsyncSession = Depends(get_db),
) -> FinanceOverview:
    """Revenue, refunds, COGS, commission, profit and margin for the requested period."""
    return await compute_finance_overview(db, period, profile_id)


@router.get("/product-breakdown", response_model=ProductFinanceBreakdown)
async def get_product_finance_breakdown(
    profile_id: CurrentProfileId,
    period: str = Query(default="30d", pattern="^(7d|30d|all)$"),
    db: AsyncSession = Depends(get_db),
) -> ProductFinanceBreakdown:
    """Per-product P&L breakdown with marketplace commission for the requested period."""
    return await compute_product_finance_breakdown(db, period, profile_id)


@router.get("/idle-capital", response_model=IdleCapitalSummary)
async def get_idle_capital(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> IdleCapitalSummary:
    """Stoğa bağlı atıl sermaye analizi — slow mover tespiti ve kilitli sermaye özeti."""
    return await compute_idle_capital(db, profile_id=profile_id)


async def _stream_action_plan(
    overview: FinanceOverview,
    idle_capital_cents: int,
    request_start: float,
) -> AsyncGenerator[str, None]:
    user_message = build_prompt(
        period_label=PERIOD_LABELS.get(overview.period, overview.period),
        net_revenue_tl=overview.net_revenue_cents / 100.0,
        gross_profit_tl=overview.gross_profit_cents / 100.0,
        profit_margin=overview.profit_margin,
        return_rate=overview.return_rate,
        avg_basket_tl=overview.avg_basket_cents / 100.0,
        order_count=overview.order_count,
        idle_capital_cents=idle_capital_cents,
    )
    messages: list[dict] = [{"role": "user", "content": user_message}]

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
            "finance_action.request",
            period=overview.period,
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

    except Exception as exc:  # noqa: BLE001
        log.error(
            "finance_action.request",
            period=overview.period,
            outcome="upstream_error",
            error=str(exc),
        )
        import traceback
        print("=== FINANCE HATA ===", traceback.format_exc())
        yield _sse({"error": "Aksiyon planı yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/action-plan")
@limiter.limit("10/minute")
async def action_plan(
    request: Request,  # noqa: ARG001
    profile_id: CurrentProfileId,
    period: str = Query(default="30d", pattern="^(7d|30d|all)$"),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    request_start = time.monotonic()

    try:
        await ensure_budget()
    except BudgetExceededError:

        async def _budget_error() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_error(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    overview = await compute_finance_overview(db, period, profile_id)
    idle_summary = await compute_idle_capital(db, profile_id=profile_id)

    return StreamingResponse(
        _stream_action_plan(overview, idle_summary.slow_movers_locked_cents, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Phase 22 — Velocity-Based Dynamic Pricing
# ---------------------------------------------------------------------------


@router.get("/pricing-recommendations", response_model=PricingRecommendationList)
async def get_pricing_recommendations(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> PricingRecommendationList:
    """Velocity-based pricing recommendations for all active products."""
    return await compute_pricing_recommendations(db, profile_id=profile_id)


async def _stream_pricing_action(
    product_id: int,
    rec_action: str,
    current_price_cents: int,
    suggested_price_cents: int,
    change_pct: float,
    velocity_30d: float,
    stock_quantity: int,
    expected_delta_cents: int,
    product_name: str,
    request_start: float,
) -> AsyncGenerator[str, None]:
    messages = build_pricing_prompt(
        product_name=product_name,
        action=rec_action,
        current_price_cents=current_price_cents,
        suggested_price_cents=suggested_price_cents,
        change_pct=change_pct,
        velocity_30d=velocity_30d,
        stock_quantity=stock_quantity,
        expected_delta_cents=expected_delta_cents,
    )

    prompt_tokens = 0
    completion_tokens = 0

    try:
        async for delta, usage in stream_gemini(
            messages,
            max_output_tokens=PRICING_MAX_TOKENS,
            temperature=PRICING_TEMP,
        ):
            if delta is not None:
                yield _sse({"delta": delta})
            if usage is not None:
                prompt_tokens = usage["prompt_tokens"]
                completion_tokens = usage["completion_tokens"]

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "pricing_action.request",
            product_id=product_id,
            action=rec_action,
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

    except Exception as exc:  # noqa: BLE001
        log.error(
            "pricing_action.request",
            product_id=product_id,
            outcome="upstream_error",
            error=str(exc),
        )
        import traceback
        print("=== FINANCE HATA ===", traceback.format_exc())
        yield _sse({"error": "Fiyat stratejisi yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/pricing-action")
@limiter.limit("10/minute")
async def get_pricing_action(
    request: Request,  # noqa: ARG001
    profile_id: CurrentProfileId,
    product_id: int = Query(..., gt=0),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE: AI-generated pricing strategy for a single product recommendation."""
    request_start = time.monotonic()

    try:
        await ensure_budget()
    except BudgetExceededError:

        async def _budget_error() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_error(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # Compute recommendations and find the target product
    recs = await compute_pricing_recommendations(db, profile_id=profile_id)
    found_rec = None
    for r in recs.increases + recs.decreases:
        if r.product_id == product_id:
            found_rec = r
            break

    if found_rec is None:
        # Return 404 as an SSE error frame so the client gets a consistent content-type
        async def _not_found() -> AsyncGenerator[str, None]:
            yield _sse({"error": f"Ürün {product_id} için fiyatlandırma önerisi bulunamadı.", "code": SSEErrorCode.VALIDATION_ERROR})
            yield _sse({"done": True})

        return StreamingResponse(
            _not_found(),
            status_code=404,
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    return StreamingResponse(
        _stream_pricing_action(
            product_id=found_rec.product_id,
            rec_action=found_rec.action,
            current_price_cents=found_rec.current_price_cents,
            suggested_price_cents=found_rec.suggested_price_cents,
            change_pct=found_rec.change_pct,
            velocity_30d=found_rec.velocity_30d,
            stock_quantity=found_rec.stock_quantity,
            expected_delta_cents=found_rec.expected_monthly_revenue_delta_cents,
            product_name=found_rec.product_name,
            request_start=request_start,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
