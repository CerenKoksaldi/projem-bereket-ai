"""Rakip Radarı matching service.

Implements the competitor-matching algorithm ported from
``BereketAI/modules/rakip_radari.py``.

Algorithm:
1. Fetch our Product by product_id (404 if not found).
2. Fetch all competitors in same category ordered by rating DESC.
3. Prioritise scent matches first (stable sort).
4. Deduplicate by source_site — at most ONE competitor per site.
5. Take up to 3 (one per unique shop).
6. If still < 3, extend from any category using same site-dedup logic.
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


def _deduplicate_by_site(
    candidates: list[CompetitorProduct],
    seen_sites: set[str],
    limit: int,
) -> list[CompetitorProduct]:
    """Return up to `limit` candidates, picking at most one per source_site.

    `seen_sites` is mutated in-place so callers can chain multiple passes.
    """
    selected: list[CompetitorProduct] = []
    for c in candidates:
        if c.source_site not in seen_sites:
            seen_sites.add(c.source_site)
            selected.append(c)
            if len(selected) >= limit:
                break
    return selected


async def find_matches(
    db: AsyncSession, product_id: int, profile_id: int = 1
) -> CompetitorMatchResult:
    """Return up to 3 competitor matches for the given product.

    Each match comes from a DIFFERENT source_site so the bar chart never
    shows the same shop name more than once.

    Raises ``HTTPException(404)`` if the product does not exist.
    """
    # Step 1: fetch our product — scoped to profile for security
    product_result = await db.execute(
        select(Product).where(Product.id == product_id, Product.business_profile_id == profile_id)
    )
    product: Product | None = product_result.scalar_one_or_none()

    if product is None:
        raise HTTPException(status_code=404, detail=f"Ürün bulunamadı: id={product_id}")

    product_scent = product.attributes.get("scent") if product.attributes else None

    our_summary = OurProductSummary(
        id=product.id,
        name=product.name,
        category=product.category,
        scent=product_scent,
        materials=list(product.materials),
        price_cents=product.price_cents,
        rating_avg=product.rating_avg,
    )

    # Step 2: fetch all competitors in the same category, best-rated first
    cat_result = await db.execute(
        select(CompetitorProduct)
        .where(
            CompetitorProduct.business_profile_id == profile_id,
            CompetitorProduct.category == product.category,
        )
        .order_by(CompetitorProduct.rating_avg.desc())
    )
    cat_candidates = list(cat_result.scalars().all())

    # Step 3: stable-sort so scent matches bubble to front
    if product_scent:
        cat_candidates.sort(key=lambda c: (c.scent != product_scent, -(c.rating_avg or 0)))

    # Step 4: one per source_site
    seen_sites: set[str] = set()
    selected = _deduplicate_by_site(cat_candidates, seen_sites, _MAX_MATCHES)

    # Step 5: global fallback if same-category pool couldn't fill 3 unique sites
    if len(selected) < _MAX_MATCHES:
        fallback_result = await db.execute(
            select(CompetitorProduct)
            .where(CompetitorProduct.business_profile_id == profile_id)
            .order_by(CompetitorProduct.rating_avg.desc())
        )
        fallback_candidates = list(fallback_result.scalars().all())

        already_selected_ids = {c.id for c in selected}
        remaining = [c for c in fallback_candidates if c.id not in already_selected_ids]
        selected += _deduplicate_by_site(remaining, seen_sites, _MAX_MATCHES - len(selected))

    log.info(
        "competitor_analysis.find_matches",
        product_id=product_id,
        category=product.category,
        scent=product_scent,
        matches_found=len(selected),
        sites=[c.source_site for c in selected],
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
