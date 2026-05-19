"""Bereket Insight Engine — cross-module signal gatherer.

Fans out parallel reads to three existing services (forecast.cashflow,
forecast.stockout, finance.idle_capital) plus competitor matching,
then collapses everything into a flat ``InsightSignals`` snapshot for
the LLM prompt.

Profile-aware: all DB reads use ``profile_id`` for tenant isolation,
except ``compute_idle_capital()`` which currently scans all profiles
(known limitation — tracked separately).
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.schemas.insight import InsightSignals
from app.services.competitor_analysis import find_matches
from app.services.finance import compute_idle_capital
from app.services.forecast import cashflow_forecast, compute_stockout_risk

log = structlog.get_logger()


async def _find_top_selling_product_id(
    db: AsyncSession, profile_id: int, days: int = 30
) -> int | None:
    """Return the product_id with the highest total_quantity in the last N days.

    Returns None if there are no sales (no point comparing to competitors).
    """
    cutoff = datetime.now(UTC) - dt.timedelta(days=days)
    row = (
        await db.execute(
            select(OrderItem.product_id, func.sum(OrderItem.quantity).label("total_qty"))
            .join(Order, Order.id == OrderItem.order_id)
            .where(
                Order.business_profile_id == profile_id,
                Order.order_date >= cutoff,
                Order.status != "iptal",
                OrderItem.product_id.is_not(None),
            )
            .group_by(OrderItem.product_id)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(1)
        )
    ).first()
    if row is None or row.product_id is None:
        return None
    return int(row.product_id)


async def _competitor_signal(
    db: AsyncSession, profile_id: int
) -> tuple[str | None, float | None]:
    """Return (top_selling_product_name, avg_price_gap_pct) or (None, None).

    Price gap is computed as:
        (our_price - avg_competitor_price) / our_price * 100
    Positive value = we are more expensive than the average competitor.
    """
    product_id = await _find_top_selling_product_id(db, profile_id)
    if product_id is None:
        return None, None

    try:
        match_result = await find_matches(db, product_id, profile_id)
    except Exception as exc:  # noqa: BLE001 — competitor data may be missing for new profiles
        log.warning("insight.competitor_lookup_failed", product_id=product_id, error=str(exc))
        return None, None

    if not match_result.competitors:
        return match_result.our_product.name, None

    our_price = match_result.our_product.price_cents
    if our_price <= 0:
        return match_result.our_product.name, None

    avg_competitor_price = sum(c.price_cents for c in match_result.competitors) / len(
        match_result.competitors
    )
    gap_pct = round((our_price - avg_competitor_price) / our_price * 100, 1)
    return match_result.our_product.name, gap_pct


async def _idle_signal(
    db: AsyncSession, profile_id: int
) -> tuple[str | None, float | None]:
    """Return (top_idle_product_name, locked_tl) restricted to this profile.

    compute_idle_capital() does not filter by profile internally, so we
    filter its results down to the active profile here by joining against
    Product.business_profile_id.
    """
    summary = await compute_idle_capital(db)
    if not summary.slow_movers:
        return None, None

    # Filter to current profile
    slow_ids = [m.product_id for m in summary.slow_movers]
    if not slow_ids:
        return None, None

    profile_product_ids = set(
        (
            await db.execute(
                select(Product.id).where(
                    Product.id.in_(slow_ids),
                    Product.business_profile_id == profile_id,
                )
            )
        )
        .scalars()
        .all()
    )

    for mover in summary.slow_movers:
        if mover.product_id in profile_product_ids:
            locked_tl = mover.locked_cents / 100.0
            return mover.product_name, locked_tl

    return None, None


async def _cashflow_signal(
    db: AsyncSession, profile_id: int
) -> tuple[str | None, int | None]:
    """Return (first_danger_date_iso, days_until_danger) or (None, None)."""
    projection = await cashflow_forecast(db, horizon_days=14, profile_id=profile_id)
    if projection.first_danger_date is None:
        return None, None

    today = datetime.now(UTC).date()
    try:
        danger_date = dt.date.fromisoformat(projection.first_danger_date)
        days_until = max(0, (danger_date - today).days)
    except ValueError:
        days_until = 0

    return projection.first_danger_date, days_until


async def _stockout_signal(
    db: AsyncSession, profile_id: int
) -> tuple[str | None, str | None, float | None]:
    """Return (product_name, severity, days_until_stockout) for the top risk."""
    risk = await compute_stockout_risk(db, profile_id=profile_id)
    if not risk.items:
        return None, None, None

    # Sort already places highest-severity / lowest-days first
    top = risk.items[0]
    # Skip "düşük" — not interesting enough for an insight
    if top.severity == "düşük":
        return None, None, None

    return top.name, top.severity, top.days_until_stockout


async def gather_insight_signals(
    db: AsyncSession,
    profile_id: int,
) -> InsightSignals:
    """Fetch all four signals sequentially and bundle them as ``InsightSignals``."""
    cashflow_date, cashflow_days = await _cashflow_signal(db, profile_id)
    stockout_name, stockout_sev, stockout_days = await _stockout_signal(db, profile_id)
    idle_name, idle_tl = await _idle_signal(db, profile_id)
    comp_name, comp_gap = await _competitor_signal(db, profile_id)

    signals = InsightSignals(
        cashflow_danger_date=cashflow_date,
        cashflow_days_until_danger=cashflow_days,
        top_stockout_product=stockout_name,
        top_stockout_severity=stockout_sev,
        top_stockout_days=stockout_days,
        top_idle_product=idle_name,
        top_idle_locked_tl=idle_tl,
        competitor_product_name=comp_name,
        competitor_price_gap_pct=comp_gap,
    )

    log.info(
        "insight.signals_gathered",
        profile_id=profile_id,
        has_cashflow_signal=cashflow_date is not None,
        has_stockout_signal=stockout_name is not None,
        has_idle_signal=idle_name is not None,
        has_competitor_signal=comp_name is not None,
    )
    return signals
