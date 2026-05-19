"""Pazaryeri Komutanı API.

GET  /api/v1/marketplaces                    — list 3 marketplace accounts with listing counts
GET  /api/v1/marketplaces/overview           — cross-platform analytics
GET  /api/v1/marketplaces/listings           — product comparison across platforms
GET  /api/v1/marketplaces/optimize           — SSE stream of AI optimization advice
PATCH /api/v1/marketplaces/listings/{id}     — update price/stock/status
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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.client import stream_gemini
from app.ai.prompts.pazaryeri_optimize import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.db.models.marketplace import MarketplaceAccount, MarketplaceListing
from app.db.models.product import Product
from app.db.session import get_db
from app.schemas.marketplace import (
    ListingUpdateRequest,
    ListingUpdateResponse,
    MarketplaceAccountRead,
    MarketplaceListingRead,
    MarketplaceOverview,
    MarketplaceProductComparison,
)
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode
from app.services.marketplace_assistant import (
    _listing_to_read,
    compute_marketplace_overview,
    compute_optimization_context,
    get_product_comparison,
)

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/marketplaces", tags=["marketplaces"])


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# GET /marketplaces — list accounts with listing counts
# ---------------------------------------------------------------------------


@router.get("", response_model=list[MarketplaceAccountRead])
async def list_marketplaces(
    db: AsyncSession = Depends(get_db),
) -> list[MarketplaceAccountRead]:
    stmt = (
        select(MarketplaceAccount)
        .options(selectinload(MarketplaceAccount.listings))
        .order_by(MarketplaceAccount.id)
    )
    result = await db.execute(stmt)
    accounts = result.scalars().all()

    return [
        MarketplaceAccountRead(
            id=acc.id,
            name=acc.name,
            code=acc.code,
            commission_rate=acc.commission_rate,
            color_hex=acc.color_hex,
            logo_url=acc.logo_url,
            is_connected=acc.is_connected,
            last_sync_at=acc.last_sync_at,
            listing_count=len(acc.listings),
        )
        for acc in accounts
    ]


# ---------------------------------------------------------------------------
# GET /marketplaces/overview — aggregated analytics
# ---------------------------------------------------------------------------


@router.get("/overview", response_model=MarketplaceOverview)
async def marketplace_overview(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> MarketplaceOverview:
    return await compute_marketplace_overview(db, profile_id)


# ---------------------------------------------------------------------------
# GET /marketplaces/listings?product_id=X — product comparison
# ---------------------------------------------------------------------------


@router.get("/listings", response_model=MarketplaceProductComparison)
async def product_comparison(
    product_id: int = Query(..., description="Ürün ID"),
    db: AsyncSession = Depends(get_db),
) -> MarketplaceProductComparison:
    try:
        return await get_product_comparison(db, product_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# SSE: GET /marketplaces/optimize?product_id=X — AI optimization advice
# ---------------------------------------------------------------------------


async def _stream_optimize(
    product_id: int,
    ctx: dict,
    request_start: float,
) -> AsyncGenerator[str, None]:
    user_message = build_prompt(
        product_name=ctx["product_name"],
        product_category=ctx["product_category"],
        platforms=ctx["platforms"],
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
            "marketplace_optimize.request",
            product_id=product_id,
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
            "marketplace_optimize.request",
            product_id=product_id,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Pazaryeri optimizasyonu yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/optimize")
@limiter.limit("10/minute")
async def optimize_marketplace(
    request: Request,  # noqa: ARG001
    product_id: int = Query(..., description="Ürün ID"),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream AI-powered marketplace commission optimization advice."""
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

    try:
        ctx = await compute_optimization_context(db, product_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return StreamingResponse(
        _stream_optimize(product_id, ctx, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# PATCH /marketplaces/listings/{listing_id} — update listing
# ---------------------------------------------------------------------------


@router.patch("/listings/{listing_id}", response_model=ListingUpdateResponse)
async def update_listing(
    listing_id: int,
    body: ListingUpdateRequest,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> ListingUpdateResponse:
    """Update price, stock, or status for a marketplace listing."""
    stmt = (
        select(MarketplaceListing)
        .join(Product, Product.id == MarketplaceListing.product_id)
        .where(
            MarketplaceListing.id == listing_id,
            Product.business_profile_id == profile_id,
        )
        .options(selectinload(MarketplaceListing.marketplace))
    )
    result = await db.execute(stmt)
    listing = result.scalar_one_or_none()

    if listing is None:
        raise HTTPException(
            status_code=404,
            detail=f"Listeleme bulunamadı: id={listing_id}",
        )

    if body.listing_price_cents is not None:
        listing.listing_price_cents = body.listing_price_cents

    if body.listing_stock is not None:
        listing.listing_stock = body.listing_stock

    if body.status is not None:
        listing.status = body.status

    import datetime  # noqa: PLC0415
    from zoneinfo import ZoneInfo  # noqa: PLC0415
    listing.last_updated_at = datetime.datetime.now(ZoneInfo("UTC"))

    await db.commit()
    await db.refresh(listing)

    # Re-load marketplace relationship after refresh
    stmt2 = (
        select(MarketplaceListing)
        .where(MarketplaceListing.id == listing_id)
        .options(selectinload(MarketplaceListing.marketplace))
    )
    result2 = await db.execute(stmt2)
    listing = result2.scalar_one()

    return ListingUpdateResponse(listing=_listing_to_read(listing))
