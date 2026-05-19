"""Reviews API.

GET  /api/v1/reviews                       — paginated list of product reviews
GET  /api/v1/reviews/summary               — aggregated review stats
POST /api/v1/reviews/classify-all          — hybrid-classify all unclassified reviews
GET  /api/v1/reviews/{review_id}/draft-reply — stream a Groq-drafted reply via SSE
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.client import get_groq_client, stream_gemini
from app.ai.prompts.yorum_cevap import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.db.models.product import Product  # noqa: F401 — for selectinload
from app.db.models.review import Review
from app.db.session import get_db
from app.schemas.analytics import RatingPoint
from app.schemas.page import Page
from app.schemas.review import ReviewFilterParams, ReviewRead
from app.schemas.review_summary import ReviewSummary, SentimentCount
from app.schemas.yorum_analiz import YorumAnalizResult
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.review_classifier import classify_review_hybrid
from app.services.sse_errors import SSEErrorCode
from app.services.yorum_analiz import analyze_chronic_issues

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/reviews", tags=["reviews"])


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


def _build_review_read(review: Review) -> ReviewRead:
    return ReviewRead(
        id=review.id,
        external_id=review.external_id,
        product_id=review.product_id,
        product_code=review.product.code if review.product is not None else None,
        customer_id=review.customer_id,
        customer_name=review.customer_name,
        rating=review.rating,
        title=review.title,
        body=review.body,
        sentiment=review.sentiment,
        verified_purchase=review.verified_purchase,
        helpful_votes=review.helpful_votes,
        date=review.date,
        reply_from_seller=review.reply_from_seller,
        complaint_category=review.complaint_category,
    )


@router.get("", response_model=Page[ReviewRead])
async def list_reviews(
    profile_id: CurrentProfileId,
    params: ReviewFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[ReviewRead]:
    """Return a paginated list of product reviews, sorted by date DESC."""
    base_query = select(Review).where(Review.business_profile_id == profile_id)

    if params.product_id is not None:
        base_query = base_query.where(Review.product_id == params.product_id)
    if params.sentiment is not None:
        base_query = base_query.where(Review.sentiment == params.sentiment)
    if params.rating is not None:
        base_query = base_query.where(Review.rating == params.rating)
    if params.min_rating is not None:
        base_query = base_query.where(Review.rating >= params.min_rating)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.options(selectinload(Review.product))
        .order_by(Review.date.desc())
        .limit(params.limit)
        .offset(params.offset)
    )
    reviews = list(items_result.scalars().all())

    return Page[ReviewRead](
        items=[_build_review_read(r) for r in reviews],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.get("/summary", response_model=ReviewSummary)
async def reviews_summary(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> ReviewSummary:
    """Aggregated review stats: total, avg rating, sentiment counts, rating distribution, reply rate, complaint category counts."""
    # Total + avg + reply count
    totals_result = await db.execute(
        select(
            func.count(Review.id),
            func.coalesce(func.avg(Review.rating), 0.0),
            func.sum(case((Review.reply_from_seller.is_not(None), 1), else_=0)),
        ).where(Review.business_profile_id == profile_id)
    )
    total, avg_rating, reply_count = totals_result.one()

    # Sentiment counts
    sentiment_result = await db.execute(
        select(Review.sentiment, func.count(Review.id))
        .where(Review.business_profile_id == profile_id)
        .group_by(Review.sentiment)
    )
    sentiments = [
        SentimentCount(sentiment=str(s), count=int(c)) for s, c in sentiment_result.all()
    ]

    # Rating distribution (1..5, fill missing)
    rating_result = await db.execute(
        select(Review.rating, func.count(Review.id))
        .where(Review.business_profile_id == profile_id)
        .group_by(Review.rating)
    )
    rating_map = {int(r): int(c) for r, c in rating_result.all()}
    distribution = [
        RatingPoint(rating=i, count=rating_map.get(i, 0)) for i in range(1, 6)
    ]

    # Complaint category counts
    packaging_result = await db.execute(
        select(func.count(Review.id)).where(
            Review.business_profile_id == profile_id,
            Review.complaint_category == "packaging",
        )
    )
    packaging_count = int(packaging_result.scalar_one() or 0)

    logistics_result = await db.execute(
        select(func.count(Review.id)).where(
            Review.business_profile_id == profile_id,
            Review.complaint_category == "logistics",
        )
    )
    logistics_count = int(logistics_result.scalar_one() or 0)

    # Adjusted rating avg: logistics hariç tüm review'ların rating ortalaması
    adjusted_result = await db.execute(
        select(func.coalesce(func.avg(Review.rating), 0.0)).where(
            Review.business_profile_id == profile_id,
            Review.complaint_category != "logistics",
        )
    )
    adjusted_avg = float(adjusted_result.scalar_one() or 0.0)

    return ReviewSummary(
        total=int(total or 0),
        avg_rating=float(avg_rating or 0.0),
        sentiment_counts=sentiments,
        rating_distribution=distribution,
        reply_rate=(float(reply_count or 0) / float(total)) if total else 0.0,
        packaging_complaint_count=packaging_count,
        logistics_complaint_count=logistics_count,
        adjusted_rating_avg=adjusted_avg,
    )


@router.post("/classify-all", status_code=202)
@limiter.limit("2/minute")
async def classify_all_reviews(
    request: Request,  # noqa: ARG001 — required by slowapi
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Tüm review'ları hibrit sınıflandır (admin tool, 2/min).

    complaint_category NULL olan review'ları bulur, her birine hybrid
    classifier uygular ve DB'yi günceller. Token kullanımı record edilir.
    """
    client = get_groq_client()

    unclassified_result = await db.execute(
        select(Review).where(
            Review.complaint_category.is_(None),
            Review.business_profile_id == profile_id,
        )
    )
    reviews = list(unclassified_result.scalars().all())

    classified_count = 0
    for review in reviews:
        category = await classify_review_hybrid(review.body, client)
        review.complaint_category = category
        classified_count += 1

    if classified_count > 0:
        await db.commit()

    log.info(
        "reviews.classify_all.complete",
        classified_count=classified_count,
    )
    return {"classified_count": classified_count}


async def _stream_reply(review: Review, request_start: float) -> AsyncGenerator[str, None]:
    user_message = build_prompt(
        customer_name=review.customer_name,
        product_name=review.product.name if review.product else "ürün",
        rating=review.rating,
        sentiment=review.sentiment,
        body=review.body,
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
            "review_reply.request",
            review_id=review.id,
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
        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.error(
            "review_reply.request",
            review_id=review.id,
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
        yield _sse({"done": True})


@router.get("/{review_id}/draft-reply")
@limiter.limit("10/minute")
async def draft_reply(
    request: Request,  # noqa: ARG001 — required by slowapi
    review_id: int,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a Groq-drafted reply for a single review via SSE."""
    request_start = time.monotonic()

    try:
        await ensure_budget()
    except BudgetExceededError:
        log.warning(
            "review_reply.request",
            review_id=review_id,
            latency_ms=0,
            outcome="budget_exceeded",
        )

        async def _budget_error() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı.", "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})

        return StreamingResponse(
            _budget_error(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    result = await db.execute(
        select(Review)
        .where(Review.id == review_id, Review.business_profile_id == profile_id)
        .options(selectinload(Review.product))
    )
    review = result.scalar_one_or_none()
    if review is None:
        raise HTTPException(status_code=404, detail="Yorum bulunamadı.")

    return StreamingResponse(
        _stream_reply(review, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Per-product AI Yorum Özeti (chronic-issue diagnosis)
# ---------------------------------------------------------------------------


@router.get(
    "/product/{product_id}/ai-analysis",
    response_model=YorumAnalizResult,
)
@limiter.limit("20/minute")
async def get_product_ai_analysis(
    request: Request,  # noqa: ARG001 — required by slowapi
    response: Response,
    product_id: int,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> YorumAnalizResult:
    """Return a 2-sentence AI diagnosis of chronic issues for a product.

    Auto-fires when the product detail drawer opens. Result is cacheable
    for 5 minutes browser-side to avoid burning tokens on every drawer
    open/close.
    """
    result = await analyze_chronic_issues(db, product_id=product_id, profile_id=profile_id)
    response.headers["Cache-Control"] = "private, max-age=300"
    return result
