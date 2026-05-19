"""Öngörü Merkezi (Forecast Center) API.

GET /api/v1/forecast/demand?product_id=N&horizon_days=30  — demand forecast for one SKU
GET /api/v1/forecast/stockout-risk                        — stockout risk list
GET /api/v1/forecast/churn-risk                           — customer churn risk list
GET /api/v1/forecast/cashflow?horizon_days=60             — cash flow projection
GET /api/v1/forecast/brief                                — SSE: AI-generated brief (rate-limited)
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import stream_gemini
from app.ai.prompts.ongoru_brief import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.db.session import get_db
from fastapi import Query

from app.schemas.forecast import (
    AnnualForecast,
    CashFlowProjection,
    CustomerChurnList,
    DemandForecast,
    SafetyStockList,
    StockoutRiskList,
)
from app.services.forecast import (
    cashflow_forecast,
    compute_annual_forecast,
    compute_demand_forecast,
    compute_safety_stock,
    compute_stockout_risk,
    predict_churn_risk,
)
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/forecast", tags=["forecast"])


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("/demand", response_model=DemandForecast)
async def demand_forecast(
    profile_id: CurrentProfileId,
    product_id: int = Query(..., gt=0),
    horizon_days: int = 30,
    db: AsyncSession = Depends(get_db),
) -> DemandForecast:
    return await compute_demand_forecast(db, product_id, horizon_days, profile_id)


@router.get("/stockout-risk", response_model=StockoutRiskList)
async def stockout_risk(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StockoutRiskList:
    return await compute_stockout_risk(db, profile_id=profile_id)


@router.get("/churn-risk", response_model=CustomerChurnList)
async def churn_risk(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> CustomerChurnList:
    return await predict_churn_risk(db, profile_id=profile_id)


@router.get("/cashflow", response_model=CashFlowProjection)
async def cashflow(
    profile_id: CurrentProfileId,
    horizon_days: int = 60,
    db: AsyncSession = Depends(get_db),
) -> CashFlowProjection:
    return await cashflow_forecast(db, horizon_days, profile_id=profile_id)


@router.get("/safety-stock", response_model=SafetyStockList)
async def get_safety_stock(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> SafetyStockList:
    return await compute_safety_stock(db, profile_id=profile_id)


@router.get("/annual", response_model=AnnualForecast)
async def get_annual_forecast(
    profile_id: CurrentProfileId,
    product_id: int = Query(..., gt=0),
    db: AsyncSession = Depends(get_db),
) -> AnnualForecast:
    return await compute_annual_forecast(db, product_id, profile_id=profile_id)


async def _stream_brief(
    top_stockout: list[dict],
    top_churn: list[dict],
    cashflow_summary: dict,
    request_start: float,
) -> AsyncGenerator[str, None]:
    user_message = build_prompt(
        top_stockout=top_stockout,
        top_churn=top_churn,
        cashflow_summary=cashflow_summary,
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
            "forecast_brief.request",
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
            "forecast_brief.request",
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Öngörü özeti yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/brief")
@limiter.limit("10/minute")
async def forecast_brief(
    request: Request,  # noqa: ARG001
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE: AI-generated brief covering all four forecasts."""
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

    # 1) Load top 3 stockout
    stockout_list = await compute_stockout_risk(db, profile_id=profile_id)
    top_stockout = [
        {
            "name": item.name,
            "days_until_stockout": item.days_until_stockout,
            "current_stock": item.current_stock,
        }
        for item in stockout_list.items[:3]
    ]

    # 2) Load top 3 churn
    churn_list = await predict_churn_risk(db, profile_id=profile_id)
    top_churn = [
        {
            "customer_email": item.customer_email,
            "days_since_last": item.days_since_last,
            "total_spent_tl": item.total_spent_cents / 100.0,
        }
        for item in churn_list.items[:3]
    ]

    # 3) Load cashflow summary
    cashflow_proj = await cashflow_forecast(db, horizon_days=60, profile_id=profile_id)
    first_danger_date = cashflow_proj.first_danger_date
    if first_danger_date is not None:
        import datetime
        danger_dt = datetime.date.fromisoformat(first_danger_date)
        today = datetime.datetime.now(datetime.timezone.utc).date()
        days_to_danger: int | None = (danger_dt - today).days
    else:
        days_to_danger = None

    cashflow_summary = {
        "end_balance_tl": cashflow_proj.end_balance_cents / 100.0,
        "days_to_danger": days_to_danger,
        "total_in_tl": cashflow_proj.total_in_cents / 100.0,
        "total_out_tl": cashflow_proj.total_out_cents / 100.0,
    }

    return StreamingResponse(
        _stream_brief(top_stockout, top_churn, cashflow_summary, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
