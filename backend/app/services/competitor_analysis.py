"""Rakip Radarı matching service.

Implements the competitor-matching algorithm ported from
``BereketAI/modules/rakip_radari.py``.

Algorithm:
1. Fetch our Product by product_id (404 if not found).
2. Filter competitors by same category.
3. Within that filtered set, try scent match first (up to 3).
4. If scent match gives < 3, fill with other competitors in same category
   (by rating_avg DESC), skipping already-selected ids.
5. If still < 3 and category filter is empty, fallback to any 3 competitors
   (by rating_avg DESC).
6. Always return up to 3 competitors.
"""

from __future__ import annotations

import structlog
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.competitor_product import CompetitorProduct
from app.db.models.product import Product
from app.schemas.competitor_match import CompetitorMatch, CompetitorMatchResult, OurProductSummary

log = structlog.get_logger()

_MAX_MATCHES = 3


async def find_matches(db: AsyncSession, product_id: int) -> CompetitorMatchResult:
    """Return up to 3 competitor matches for the given product.

    Raises ``HTTPException(404)`` if the product does not exist.
    """
    # Step 1: fetch our product
    product_result = await db.execute(select(Product).where(Product.id == product_id))
    product: Product | None = product_result.scalar_one_or_none()

    if product is None:
        raise HTTPException(status_code=404, detail=f"Ürün bulunamadı: id={product_id}")

    our_summary = OurProductSummary(
        id=product.id,
        name=product.name,
        category=product.category,
        scent=product.scent,
        materials=list(product.materials),
        price_cents=product.price_cents,
        rating_avg=product.rating_avg,
    )

    selected: list[CompetitorProduct] = []

    # Step 3: scent match within same category (if our product has a scent)
    if product.scent:
        scent_result = await db.execute(
            select(CompetitorProduct)
            .where(
                CompetitorProduct.category == product.category,
                CompetitorProduct.scent == product.scent,
            )
            .order_by(CompetitorProduct.rating_avg.desc())
            .limit(_MAX_MATCHES)
        )
        selected = list(scent_result.scalars().all())

    # Step 4: fill remaining slots from same category (by rating_avg DESC)
    if len(selected) < _MAX_MATCHES:
        remaining_slots = _MAX_MATCHES - len(selected)
        excluded_ids = [c.id for c in selected]

        cat_query = (
            select(CompetitorProduct)
            .where(CompetitorProduct.category == product.category)
            .order_by(CompetitorProduct.rating_avg.desc())
            .limit(remaining_slots + len(excluded_ids))  # over-fetch to account for exclusions
        )
        cat_result = await db.execute(cat_query)
        cat_rows = cat_result.scalars().all()

        for row in cat_rows:
            if row.id not in excluded_ids and len(selected) < _MAX_MATCHES:
                selected.append(row)

    # Step 5: global fallback if still < 3
    if len(selected) < _MAX_MATCHES:
        remaining_slots = _MAX_MATCHES - len(selected)
        excluded_ids = [c.id for c in selected]

        fallback_result = await db.execute(
            select(CompetitorProduct)
            .order_by(CompetitorProduct.rating_avg.desc())
            .limit(remaining_slots + len(excluded_ids))
        )
        fallback_rows = fallback_result.scalars().all()

        for row in fallback_rows:
            if row.id not in excluded_ids and len(selected) < _MAX_MATCHES:
                selected.append(row)

    log.info(
        "competitor_analysis.find_matches",
        product_id=product_id,
        category=product.category,
        scent=product.scent,
        matches_found=len(selected),
    )

    competitor_matches = [
        CompetitorMatch(
            id=c.id,
            source_site=c.source_site,
            product_name=c.product_name,
            price_cents=c.price_cents,
            scent=c.scent,
            materials=list(c.materials),
            rating_avg=c.rating_avg,
            price_diff_cents=c.price_cents - product.price_cents,
        )
        for c in selected
    ]

    return CompetitorMatchResult(our_product=our_summary, competitors=competitor_matches)
