from __future__ import annotations

import datetime
import json
import time
from collections.abc import AsyncGenerator

import sqlalchemy as sa
import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import stream_gemini
from app.ai.prompts.urun_listing import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.db.models.business_profile import BusinessProfile
from app.db.models.category import Category
from app.db.models.product import Product
from app.db.session import get_db
from app.schemas.page import Page
from app.schemas.product import (
    ListingGenerateRequest,
    ProductCreateRequest,
    ProductFilterParams,
    ProductRead,
)
from app.schemas.stock_adjust import StockAdjustRequest, StockAdjustResponse
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/products", tags=["products"])


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("", response_model=Page[ProductRead])
async def list_products(
    profile_id: CurrentProfileId,
    params: ProductFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[ProductRead]:
    """Return a paginated list of products, sorted by code ASC."""
    base_query = select(Product).where(Product.business_profile_id == profile_id)

    if params.category is not None:
        base_query = base_query.where(Product.category == params.category)
    if params.is_active is not None:
        base_query = base_query.where(Product.is_active == params.is_active)
    if params.is_bestseller is not None:
        base_query = base_query.where(Product.is_bestseller == params.is_bestseller)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.order_by(Product.code.asc()).limit(params.limit).offset(params.offset)
    )
    items = list(items_result.scalars().all())

    return Page[ProductRead](
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.patch("/{product_id}/stock", response_model=StockAdjustResponse)
async def adjust_stock(
    product_id: int,
    body: StockAdjustRequest,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StockAdjustResponse:
    """Adjust stock_quantity by delta. Clamps to 0 (stock never goes negative)."""
    result = await db.execute(
        select(Product).where(Product.id == product_id, Product.business_profile_id == profile_id)
    )
    product = result.scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail="Ürün bulunamadı.")

    new_qty = max(0, product.stock_quantity + body.delta)
    product.stock_quantity = new_qty
    await db.commit()
    await db.refresh(product)
    return StockAdjustResponse(product_id=product.id, new_stock_quantity=product.stock_quantity)


async def _stream_listing(
    body: ListingGenerateRequest,
    request_start: float,
    profile_id: int,
    db: AsyncSession,
) -> AsyncGenerator[str, None]:
    """SSE generator: streams AI-generated listing content chunk by chunk."""
    # Faz 3: Aktif profil + kategori bilgisini DB'den çek.
    profile_result = await db.execute(
        select(BusinessProfile).where(BusinessProfile.id == profile_id)
    )
    profile = profile_result.scalar_one_or_none()

    category_result = await db.execute(
        select(Category).where(
            Category.business_profile_id == profile_id,
            Category.name == body.category,
        )
    )
    category = category_result.scalar_one_or_none()

    user_message = build_prompt(
        category=body.category,
        attributes=body.attributes,
        materials=body.materials,
        weight_grams=body.weight_grams,
        is_vegan=body.is_vegan,
        is_handmade=body.is_handmade,
        target_audience=body.target_audience,
        tone_of_voice=body.tone_of_voice,
        category_guidance=category.guidance_text if category else None,
        business_name=profile.name if profile else None,
        sector=profile.sector if profile else None,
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
            "listing_generator.request",
            category=body.category,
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
            "listing_generator.request",
            category=body.category,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Listing üretimi yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.post("/generate-listing")
@limiter.limit("10/minute")
async def generate_listing(
    body: ListingGenerateRequest,
    request: Request,  # noqa: ARG001
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """SSE stream: AI generates a Turkish product listing.

    Wire format identical to finance.py:action_plan.
    Yields delta chunks of raw text (the markdown-headed output).
    Frontend parses on done.
    """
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

    return StreamingResponse(
        _stream_listing(body, request_start, profile_id, db),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("", response_model=ProductRead, status_code=201)
async def create_product(
    body: ProductCreateRequest,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> ProductRead:
    """Create a new product SKU.

    Returns 409 if the product code already exists.
    Returns 422 if validation fails (e.g. negative price).
    """
    # Check for duplicate code within this profile (codes can clash across profiles)
    existing = await db.execute(
        select(Product).where(
            Product.code == body.code,
            Product.business_profile_id == profile_id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=409,
            detail=f"'{body.code}' kodlu ürün zaten mevcut.",
        )

    product = Product(
        business_profile_id=profile_id,
        code=body.code,
        name=body.name,
        category=body.category,
        subcategory=body.subcategory,
        attributes=body.attributes,
        weight_grams=body.weight_grams,
        price_cents=body.price_cents,
        cost_cents=body.cost_cents,
        currency="TRY",
        stock_quantity=body.stock_quantity,
        materials=body.materials,
        is_vegan=body.is_vegan,
        is_handmade=body.is_handmade,
        short_description=body.short_description,
        long_description=body.long_description,
        seo_keywords=body.seo_keywords,
        images=[],
        rating_avg=None,
        rating_count=0,
        created_at=datetime.date.today(),
        is_active=body.is_active,
        is_bestseller=body.is_bestseller,
        tags=[],
    )

    db.add(product)
    try:
        await db.commit()
    except sa.exc.IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"'{body.code}' kodlu ürün zaten mevcut.",
        )
    await db.refresh(product)
    return ProductRead.model_validate(product)
