"""Stok Asistanı service.

Computes per-product sales velocity, critical stock list, and an upcoming
campaign calendar for the demo year.
"""

from __future__ import annotations

import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.schemas.stock import CampaignOccasion, ProductStockSummary, StockOverview

CRITICAL_THRESHOLD = 10
VELOCITY_WINDOW_DAYS = 30


CAMPAIGNS: list[dict[str, str]] = [
    {"name": "Sevgililer Günü", "date": "02-14"},
    {"name": "Anneler Günü", "date": "05-11"},
    {"name": "Babalar Günü", "date": "06-15"},
    {"name": "Black Friday", "date": "11-28"},
    {"name": "Yılbaşı", "date": "12-31"},
]


async def _compute_velocity_map(db: AsyncSession, profile_id: int = 1) -> dict[int, float]:
    """Return per-product daily velocity over the last VELOCITY_WINDOW_DAYS days."""
    window_start = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        days=VELOCITY_WINDOW_DAYS
    )
    result = await db.execute(
        select(OrderItem.product_id, func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.order_date >= window_start, Order.business_profile_id == profile_id)
        .group_by(OrderItem.product_id)
    )
    return {
        int(pid): float(qty) / float(VELOCITY_WINDOW_DAYS) for pid, qty in result.all()
    }


def _upcoming_campaigns(today: datetime.date) -> list[CampaignOccasion]:
    occasions: list[CampaignOccasion] = []
    for c in CAMPAIGNS:
        month, day = (int(x) for x in c["date"].split("-"))
        this_year = datetime.date(today.year, month, day)
        target = this_year if this_year >= today else datetime.date(today.year + 1, month, day)
        occasions.append(
            CampaignOccasion(
                name=c["name"],
                date=target.isoformat(),
                days_until=(target - today).days,
            )
        )
    occasions.sort(key=lambda o: o.days_until)
    return occasions


async def compute_stock_overview(db: AsyncSession, profile_id: int = 1) -> StockOverview:
    velocity_map = await _compute_velocity_map(db, profile_id)

    products_result = await db.execute(
        select(Product)
        .where(Product.is_active.is_(True), Product.business_profile_id == profile_id)
        .order_by(Product.name)
    )
    products = list(products_result.scalars().all())

    summaries: list[ProductStockSummary] = []
    for p in products:
        velocity = velocity_map.get(int(p.id), 0.0)
        days_of_supply: float | None = (
            (float(p.stock_quantity) / velocity) if velocity > 0 else None
        )
        is_critical = (
            p.stock_quantity < CRITICAL_THRESHOLD
            or (days_of_supply is not None and days_of_supply < 7.0)
        )
        summaries.append(
            ProductStockSummary(
                id=int(p.id),
                name=p.name,
                category=p.category,
                stock_quantity=int(p.stock_quantity),
                daily_velocity=round(velocity, 2),
                days_of_supply=round(days_of_supply, 1) if days_of_supply is not None else None,
                is_critical=is_critical,
            )
        )

    critical = sorted(
        [s for s in summaries if s.is_critical],
        key=lambda s: (s.days_of_supply if s.days_of_supply is not None else 999.0),
    )

    today = datetime.datetime.now(datetime.timezone.utc).date()

    return StockOverview(
        critical=critical,
        all=summaries,
        upcoming_campaigns=_upcoming_campaigns(today),
    )


async def get_top_bestsellers(
    db: AsyncSession, limit: int = 3, profile_id: int = 1
) -> list[Product]:
    result = await db.execute(
        select(Product)
        .where(
            Product.is_bestseller.is_(True),
            Product.is_active.is_(True),
            Product.business_profile_id == profile_id,
        )
        .order_by(Product.rating_avg.desc().nullslast())
        .limit(limit)
    )
    return list(result.scalars().all())
