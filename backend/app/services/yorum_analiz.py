"""Per-product chronic-issue review analysis.

Pulls last-N-days reviews for a product, builds a Turkish bullet-block
of review bodies + a complaint-category breakdown, and asks Groq for a
2-sentence chronic-issue diagnosis. Non-streaming (drawer-fast).

Profile-aware: only reads reviews scoped to the active business profile.
"""

from __future__ import annotations

import datetime as dt
from collections import Counter
from datetime import UTC, datetime

import structlog
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import get_groq_client
from app.ai.prompts.yorum_analiz import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.config import get_settings
from app.db.models.product import Product
from app.db.models.review import Review
from app.schemas.yorum_analiz import YorumAnalizResult
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage

log = structlog.get_logger()

_MIN_REVIEWS = 3
_MAX_BODY_CHARS = 180  # per review, to keep token cost predictable


async def analyze_chronic_issues(
    db: AsyncSession,
    product_id: int,
    profile_id: int,
    days: int = 30,
) -> YorumAnalizResult:
    """Analyse the chronic-issue pattern across recent reviews of a product.

    Behaviour:
      - If product does not belong to the active profile → HTTPException(404).
      - If fewer than ``_MIN_REVIEWS`` in the window → status='insufficient_data'.
      - If daily AI budget is exhausted → HTTPException(503).
      - Otherwise: one Groq call, returns a 2-sentence Turkish summary.
    """
    # 1. Verify product exists and is in the active profile
    product = (
        await db.execute(
            select(Product).where(
                Product.id == product_id,
                Product.business_profile_id == profile_id,
            )
        )
    ).scalar_one_or_none()
    if product is None:
        raise HTTPException(status_code=404, detail=f"Ürün bulunamadı: id={product_id}")

    # 2. Load recent reviews for the product (scoped to profile)
    cutoff = (datetime.now(UTC) - dt.timedelta(days=days)).date()
    review_rows = list(
        (
            await db.execute(
                select(Review)
                .where(
                    Review.product_id == product_id,
                    Review.business_profile_id == profile_id,
                    Review.date >= cutoff,
                )
                .order_by(Review.date.desc())
            )
        )
        .scalars()
        .all()
    )

    if len(review_rows) < _MIN_REVIEWS:
        return YorumAnalizResult(
            product_id=product_id,
            status="insufficient_data",
            review_count=len(review_rows),
            text=None,
            complaint_counts={},
        )

    # 3. Build complaint-category breakdown
    complaint_counts: dict[str, int] = dict(
        Counter(r.complaint_category for r in review_rows if r.complaint_category)
    )

    # 4. Compose bullet block of truncated review bodies
    bullet_lines: list[str] = []
    for r in review_rows[:12]:  # cap at 12 to keep prompt size sane
        body = (r.body or "").strip().replace("\n", " ")
        if len(body) > _MAX_BODY_CHARS:
            body = body[: _MAX_BODY_CHARS - 1].rstrip() + "…"
        bullet_lines.append(f"- ({r.rating}★) {body}")
    reviews_text_block = "\n".join(bullet_lines)

    # 5. Daily AI budget gate — raise 503 instead of silently degrading
    try:
        await ensure_budget()
    except BudgetExceededError as exc:
        log.warning(
            "yorum_analiz.budget_exceeded",
            product_id=product_id,
            review_count=len(review_rows),
        )
        raise HTTPException(status_code=503, detail=exc.detail) from exc

    # 6. Single Groq call (non-streaming for snappy drawer)
    client = get_groq_client()
    settings = get_settings()

    user_content = build_prompt(
        product_name=product.name,
        review_count=len(review_rows),
        reviews_text_block=reviews_text_block,
        complaint_breakdown=complaint_counts,
    )

    response = await client.chat.completions.create(
        model=settings.groq_model,
        messages=[{"role": "user", "content": user_content}],
        max_tokens=DEFAULT_MAX_TOKENS,
        temperature=DEFAULT_TEMPERATURE,
    )

    text = (response.choices[0].message.content or "").strip()

    # 7. Record token usage (best-effort)
    try:
        usage = getattr(response, "usage", None)
        prompt_tokens = (getattr(usage, "prompt_tokens", 0) if usage else 0) or 0
        completion_tokens = (getattr(usage, "completion_tokens", 0) if usage else 0) or 0
        await record_usage(prompt_tokens, completion_tokens)
    except Exception:  # noqa: BLE001 — usage telemetry must never break the response
        pass

    log.info(
        "yorum_analiz.ok",
        product_id=product_id,
        review_count=len(review_rows),
        complaint_categories=sorted(complaint_counts.keys()),
    )

    return YorumAnalizResult(
        product_id=product_id,
        status="ok",
        review_count=len(review_rows),
        text=text,
        complaint_counts=complaint_counts,
    )
