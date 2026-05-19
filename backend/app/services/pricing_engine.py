"""Velocity-based dynamic pricing engine.

Phase 22 — Hıza Dayalı Dinamik Fiyatlandırma.

Computes pricing recommendations by segmenting products into "increase" and
"decrease" candidate buckets via velocity percentiles, then applying
confidence-weighted price adjustment formulas.
"""

from __future__ import annotations

import statistics

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product
from app.schemas.pricing import PricingRecommendation, PricingRecommendationList
from app.services.stock_assistant import _compute_velocity_map

log = structlog.get_logger()

# Days-of-supply threshold above which a slow product is a "decrease" candidate.
DECREASE_DOS_THRESHOLD = 30.0

# Multiplier applied to velocity when estimating sales lift from a discount.
DISCOUNT_SALES_LIFT = 1.5


def _percentile(values: list[float], pct: float) -> float:
    """Return the *pct*-th percentile of *values* (0-100 scale, nearest-rank)."""
    if not values:
        return 0.0
    sorted_vals = sorted(values)
    k = max(0, min(len(sorted_vals) - 1, int(round(pct / 100.0 * len(sorted_vals))) - 1))
    return sorted_vals[k]


async def compute_pricing_recommendations(
    db: AsyncSession,
    top_n: int = 8,
    profile_id: int = 1,
) -> PricingRecommendationList:
    """Return velocity-driven pricing recommendations.

    Algorithm:
    1. Fetch per-product daily velocity via _compute_velocity_map().
    2. Load all active products from DB.
    3. Segment by velocity percentile:
       - velocity > 75th pct  → "increase" candidate
       - velocity < 25th pct AND days_of_supply > 30 → "decrease" candidate
    4. Compute z-score per product; derive confidence = min(|z|/3, 1.0).
    5. Suggest price:
       - increase: current * 1.07 if confidence >= 0.6 else * 1.05
       - decrease: current * 0.88 if days_of_supply >= 180 else * 0.90
    6. Compute expected monthly revenue delta:
       - increase: (suggested - current) * velocity * 30
       - decrease: (suggested * velocity * DISCOUNT_SALES_LIFT * 30)
                   - (current * velocity * 30)
    7. Build rationale string (algorithmic, no AI).
    8. Sort each bucket by |expected_delta| DESC; take top_n each.
    """
    velocity_map = await _compute_velocity_map(db, profile_id)

    products_result = await db.execute(
        select(Product)
        .where(Product.is_active.is_(True), Product.business_profile_id == profile_id)
        .order_by(Product.id)
    )
    products = list(products_result.scalars().all())

    if not products:
        return PricingRecommendationList(
            increases=[],
            decreases=[],
            total_expected_gain_cents=0,
            total_expected_savings_cents=0,
        )

    # Build per-product velocity list (default 0 for products with no sales)
    velocities: list[float] = [velocity_map.get(int(p.id), 0.0) for p in products]

    # Percentile thresholds
    p75 = _percentile(velocities, 75)
    p25 = _percentile(velocities, 25)

    # Z-score stats
    mean_v = statistics.mean(velocities) if velocities else 0.0
    stdev_v: float
    try:
        stdev_v = statistics.stdev(velocities) if len(velocities) > 1 else 0.0
    except statistics.StatisticsError:
        stdev_v = 0.0

    increases: list[PricingRecommendation] = []
    decreases: list[PricingRecommendation] = []

    for p, v in zip(products, velocities):
        pid = int(p.id)
        current_price = int(p.price_cents)

        # Z-score and confidence
        if stdev_v > 0:
            z = (v - mean_v) / stdev_v
        else:
            z = 0.0
        confidence = min(abs(z) / 3.0, 1.0) if stdev_v > 0 else 0.5

        stock_qty = int(p.stock_quantity)
        days_of_supply: float | None = (stock_qty / v) if v > 0 else None

        # ----- INCREASE candidate -----
        if v > p75:
            if confidence >= 0.6:
                multiplier = 1.07
                change_pct = 7.0
            else:
                multiplier = 1.05
                change_pct = 5.0

            suggested = int(round(current_price * multiplier))
            delta = int((suggested - current_price) * v * 30)

            # Algorithmic rationale
            z_pct = abs(z) * 100.0 / 3.0 if stdev_v > 0 else 0.0
            rationale = (
                f"Son 30 günde günlük {v:.1f} adet satış — "
                f"piyasa ortalamasının %{z_pct:.0f} üstünde."
            )

            increases.append(
                PricingRecommendation(
                    product_id=pid,
                    product_name=p.name,
                    current_price_cents=current_price,
                    suggested_price_cents=suggested,
                    change_pct=round(change_pct, 1),
                    action="increase",
                    velocity_30d=round(v, 2),
                    stock_quantity=stock_qty,
                    expected_monthly_revenue_delta_cents=delta,
                    confidence=round(confidence, 3),
                    rationale=rationale,
                )
            )

        # ----- DECREASE candidate -----
        elif v < p25 and days_of_supply is not None and days_of_supply > DECREASE_DOS_THRESHOLD:
            if days_of_supply >= 180:
                multiplier = 0.88
                change_pct = -12.0
            else:
                multiplier = 0.90
                change_pct = -10.0

            suggested = int(round(current_price * multiplier))
            # Lifted velocity after discount
            lifted_v = v * DISCOUNT_SALES_LIFT
            delta = int((suggested * lifted_v * 30) - (current_price * v * 30))

            z_pct = abs(z) * 100.0 / 3.0 if stdev_v > 0 else 0.0
            dos_str = f"{days_of_supply:.0f}" if days_of_supply < 3650 else "3650+"
            rationale = (
                f"Son 30 günde günlük {v:.1f} adet satış — "
                f"piyasa ortalamasının %{z_pct:.0f} altında. "
                f"Mevcut stok {dos_str} günlük."
            )

            decreases.append(
                PricingRecommendation(
                    product_id=pid,
                    product_name=p.name,
                    current_price_cents=current_price,
                    suggested_price_cents=suggested,
                    change_pct=round(change_pct, 1),
                    action="decrease",
                    velocity_30d=round(v, 2),
                    stock_quantity=stock_qty,
                    expected_monthly_revenue_delta_cents=delta,
                    confidence=round(confidence, 3),
                    rationale=rationale,
                )
            )

    # Sort each bucket by expected delta magnitude DESC, take top_n
    increases.sort(key=lambda r: r.expected_monthly_revenue_delta_cents, reverse=True)
    decreases.sort(
        key=lambda r: abs(r.expected_monthly_revenue_delta_cents), reverse=True
    )

    increases = increases[:top_n]
    decreases = decreases[:top_n]

    total_gain = sum(r.expected_monthly_revenue_delta_cents for r in increases)
    total_savings = sum(r.expected_monthly_revenue_delta_cents for r in decreases)

    log.info(
        "pricing_engine.computed",
        increase_count=len(increases),
        decrease_count=len(decreases),
        total_gain_cents=total_gain,
        total_savings_cents=total_savings,
    )

    return PricingRecommendationList(
        increases=increases,
        decreases=decreases,
        total_expected_gain_cents=total_gain,
        total_expected_savings_cents=total_savings,
    )
