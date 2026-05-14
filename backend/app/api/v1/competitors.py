"""Competitors API.

GET /api/v1/competitors          — paginated list of all competitor products
GET /api/v1/competitors/matches  — up to 3 matched competitors for a given product
GET /api/v1/competitors/strategy — stream a Groq competitive strategy analysis via SSE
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
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.client import get_groq_client
from app.ai.prompts.rakip_strateji import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    build_prompt,
)
from app.config import get_settings
from app.db.models.competitor_product import CompetitorProduct
from app.db.session import get_db
from app.schemas.competitor_match import CompetitorMatchResult
from app.schemas.competitor_product import CompetitorFilterParams, CompetitorProductRead
from app.schemas.page import Page
from app.services.competitor_analysis import find_matches
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
router = APIRouter(prefix="/competitors", tags=["competitors"])


# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------


def _sse(payload: dict) -> str:
    """Format a dict as a single SSE data frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Streaming generator
# ---------------------------------------------------------------------------


async def _stream_strategy(
    match_result: CompetitorMatchResult,
    request_start: float,
) -> AsyncGenerator[str, None]:
    """Async generator yielding SSE frames for the Groq strategy analysis.

    Emits:
    - ``{"delta": "..."}`` for each non-empty content chunk
    - ``{"done": true, "usage": {...}}`` on stream completion
    - ``{"error": "..."}`` on mid-stream errors
    """
    settings = get_settings()
    client = get_groq_client()

    user_message = build_prompt(match_result)
    messages: list[dict] = [{"role": "user", "content": user_message}]

    product_id = match_result.our_product.id
    prompt_tokens = 0
    completion_tokens = 0

    try:
        stream = await client.chat.completions.create(
            model=settings.groq_model,
            messages=messages,  # type: ignore[arg-type]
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

            # Groq sends usage on the final chunk via chunk.x_groq.usage
            if chunk.x_groq is not None and chunk.x_groq.usage is not None:
                prompt_tokens = chunk.x_groq.usage.prompt_tokens or 0
                completion_tokens = chunk.x_groq.usage.completion_tokens or 0

        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.info(
            "competitor_strategy.request",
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

    except Exception as exc:  # noqa: BLE001 — deliberate broad catch for mid-stream errors
        latency_ms = int((time.monotonic() - request_start) * 1000)
        log.error(
            "competitor_strategy.request",
            product_id=product_id,
            latency_ms=latency_ms,
            outcome="upstream_error",
            error=str(exc),
        )
        yield _sse({"error": "Yanıt yarıda kesildi. Tekrar deneyin."})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.get("", response_model=Page[CompetitorProductRead])
async def list_competitors(
    params: CompetitorFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[CompetitorProductRead]:
    """Return a paginated list of competitor products, sorted by source_site ASC, product_name ASC."""
    base_query = select(CompetitorProduct)

    if params.source_site is not None:
        base_query = base_query.where(CompetitorProduct.source_site == params.source_site)
    if params.category is not None:
        base_query = base_query.where(CompetitorProduct.category == params.category)
    if params.scent is not None:
        base_query = base_query.where(CompetitorProduct.scent == params.scent)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.order_by(
            CompetitorProduct.source_site.asc(),
            CompetitorProduct.product_name.asc(),
        )
        .limit(params.limit)
        .offset(params.offset)
    )
    items = list(items_result.scalars().all())

    return Page[CompetitorProductRead](
        items=[CompetitorProductRead.model_validate(c) for c in items],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )


@router.get("/matches", response_model=CompetitorMatchResult)
async def get_competitor_matches(
    product_id: int,
    db: AsyncSession = Depends(get_db),
) -> CompetitorMatchResult:
    """Return up to 3 matched competitor products for the given product_id.

    Uses category + scent matching. Returns 404 if the product is not found.
    """
    return await find_matches(db, product_id)


@router.get("/strategy")
@limiter.limit("10/minute")
async def get_competitor_strategy(
    request: Request,  # noqa: ARG001 — required by slowapi for IP key extraction
    product_id: int,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a Groq competitive strategy analysis for the given product via SSE.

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
            "competitor_strategy.request",
            product_id=product_id,
            latency_ms=0,
            outcome="budget_exceeded",
        )

        async def _budget_error() -> AsyncGenerator[str, None]:
            yield _sse({"error": "Günlük AI kullanım limiti aşıldı."})

        return StreamingResponse(
            _budget_error(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    # Resolve matches — raises 404 if product not found
    match_result = await find_matches(db, product_id)

    return StreamingResponse(
        _stream_strategy(match_result, request_start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
