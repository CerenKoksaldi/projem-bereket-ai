"""Stok Asistanı API.

GET /api/v1/stock/overview              — critical stock + all velocities + campaigns
GET /api/v1/stock/campaign-suggestion   — SSE stream of AI-drafted campaign content
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import stream_gemini
from app.ai.prompts.kampanya_icerigi import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.db.session import get_db
from app.schemas.stock import StockOverview
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode
from app.services.stock_assistant import (
    CAMPAIGNS,
    compute_stock_overview,
    get_top_bestsellers,
)

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/stock", tags=["stock"])


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("/overview", response_model=StockOverview)
async def stock_overview(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StockOverview:
    return await compute_stock_overview(db, profile_id)


async def _stream_campaign(
    occasion_name: str,
    occasion_date: str,
    days_until: int,
    top_products: list[dict[str, str | int]],
    critical_stock_count: int,
    request_start: float,
) -> AsyncGenerator[str, None]:
    user_message = build_prompt(
        occasion_name=occasion_name,
        occasion_date=occasion_date,
        days_until=days_until,
        top_products=top_products,
        critical_stock_count=critical_stock_count,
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
            "stock_campaign.request",
            occasion=occasion_name,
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
            "stock_campaign.request",
            occasion=occasion_name,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Kampanya içeriği yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/campaign-suggestion")
@limiter.limit("10/minute")
async def campaign_suggestion(
    request: Request,  # noqa: ARG001
    profile_id: CurrentProfileId,
    occasion: str = Query(..., description="Kampanya adı"),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a campaign content draft for the requested occasion."""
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

    # Match the occasion to its computed days_until
    overview = await compute_stock_overview(db, profile_id)
    match = next((o for o in overview.upcoming_campaigns if o.name == occasion), None)
    if match is None:
        valid = ", ".join(c["name"] for c in CAMPAIGNS)
        raise HTTPException(
            status_code=400, detail=f"Geçerli kampanya: {valid}"
        )

    bestsellers = await get_top_bestsellers(db, limit=3, profile_id=profile_id)
    top_products = [
        {
            "name": p.name,
            "stock_quantity": int(p.stock_quantity),
            "category": p.category,
        }
        for p in bestsellers
    ]

    critical_count = len(overview.critical)

    return StreamingResponse(
        _stream_campaign(
            occasion_name=match.name,
            occasion_date=match.date,
            days_until=match.days_until,
            top_products=top_products,
            critical_stock_count=critical_count,
            request_start=request_start,
        ),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
