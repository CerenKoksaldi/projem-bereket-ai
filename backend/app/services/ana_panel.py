"""Ana Panel KPI aggregation service.

Computes all dashboard KPIs and the Bereket Skoru from the live database.
This module is HTTP-agnostic; the router delegates to ``build_kpis()``.

Ported from ``C:\\Users\\ceren\\BereketAI\\modules\\ana_panel.py``.

Design notes
------------
* ``iade_orani`` counts ALL returns vs ALL orders (no period filter) — matches
  v1 behaviour where iade oranı is a global store-health metric, not a
  sliding-window one.
* ``nakit_omru_gun`` always uses the last-30-day revenue regardless of the
  selected period — it represents a current cash runway snapshot, not a
  period-relative figure. Assumed daily overhead: 1 000 TL.
* All SQL uses the SQLAlchemy async ORM; no raw text queries.
* Money stays in integer cents until the Pydantic boundary (``avg_basket_cents``
  is rounded to int from the float division result).
"""

from __future__ import annotations

import structlog
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.schemas.ana_panel import BereketSkoru, DashboardKPIs

log = structlog.get_logger()

# ---------------------------------------------------------------------------
# Internal constants
# ---------------------------------------------------------------------------

# Assumed daily operational overhead in TL (documented assumption for v1).
# Used exclusively by the nakit_omru_gun estimation formula.
_ASSUMED_DAILY_OVERHEAD_TL: float = 1_000.0

# Critical-stock threshold: products with stock < 10 are flagged.
_CRITICAL_STOCK_THRESHOLD: int = 10


# ---------------------------------------------------------------------------
# Period filter helper
# ---------------------------------------------------------------------------


def _period_cutoff(period: str) -> datetime | None:
    """Return the UTC cutoff datetime for the given period string.

    Returns ``None`` for ``"all"`` (no date filter applied).
    """
    now = datetime.now(UTC)
    if period == "7d":
        return now - timedelta(days=7)
    if period == "30d":
        return now - timedelta(days=30)
    # "all" — no filter
    return None


# ---------------------------------------------------------------------------
# Bereket Skoru formula
# ---------------------------------------------------------------------------


def _compute_bereket(
    nakit_omru_gun: int,
    kritik_stok_sayisi: int,
    iade_orani: float,
    ortalama_sepet_tl: float,
    toplam_satis_adedi: int,
) -> BereketSkoru:
    """Compute Bereket sub-scores and the weighted genel score.

    Weights:
        finans      35 %
        operasyon   30 %
        musteri     20 %
        buyume      15 %

    Ported verbatim from BereketAI v1 ``ana_panel.py``.
    """
    finans_skor = min(100.0, nakit_omru_gun * 1.5)
    operasyon_skor = max(20.0, 100.0 - (kritik_stok_sayisi * 7))
    musteri_skor = max(10.0, 100.0 - (iade_orani * 8))
    buyume_skor = min(
        100.0,
        (ortalama_sepet_tl / 150) * 50 + (toplam_satis_adedi / 20) * 50,
    )

    genel_skor = (
        finans_skor * 0.35
        + operasyon_skor * 0.30
        + musteri_skor * 0.20
        + buyume_skor * 0.15
    )

    return BereketSkoru(
        finans=round(finans_skor, 2),
        operasyon=round(operasyon_skor, 2),
        musteri=round(musteri_skor, 2),
        buyume=round(buyume_skor, 2),
        genel=round(genel_skor, 2),
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


async def build_kpis(db: AsyncSession, period: str) -> DashboardKPIs:
    """Aggregate KPIs for the Ana Panel and return a ``DashboardKPIs`` model.

    Args:
        db:     AsyncSession from dependency injection.
        period: One of ``"7d"``, ``"30d"``, or ``"all"``.

    Returns:
        A fully-populated ``DashboardKPIs`` instance.
    """
    cutoff = _period_cutoff(period)

    # ------------------------------------------------------------------
    # 1. Period-filtered order aggregates
    # ------------------------------------------------------------------
    order_query = select(func.count(), func.sum(Order.total_cents)).select_from(Order)
    if cutoff is not None:
        order_query = order_query.where(Order.order_date >= cutoff)

    order_result = await db.execute(order_query)
    order_row = order_result.one()
    order_count: int = order_row[0] or 0
    total_revenue_cents: int = int(order_row[1] or 0)

    avg_basket_cents: int = (
        round(total_revenue_cents / order_count) if order_count > 0 else 0
    )

    # ------------------------------------------------------------------
    # 2. Global iade_orani (no period filter — matches v1 behaviour)
    # ------------------------------------------------------------------
    all_orders_result = await db.execute(
        select(func.count()).select_from(Order)
    )
    all_orders_count: int = all_orders_result.scalar_one()

    all_returns_result = await db.execute(
        select(func.count()).select_from(ReturnItem)
    )
    all_returns_count: int = all_returns_result.scalar_one()

    iade_orani: float = (
        (all_returns_count / all_orders_count * 100.0) if all_orders_count > 0 else 0.0
    )

    # ------------------------------------------------------------------
    # 3. Critical stock count
    # ------------------------------------------------------------------
    critical_stock_result = await db.execute(
        select(func.count())
        .select_from(Product)
        .where(Product.stock_quantity < _CRITICAL_STOCK_THRESHOLD)
    )
    critical_stock_count: int = critical_stock_result.scalar_one()

    # ------------------------------------------------------------------
    # 4. nakit_omru_gun — always last-30d revenue, period-independent
    # ------------------------------------------------------------------
    last_30d_cutoff = datetime.now(UTC) - timedelta(days=30)
    last_30d_result = await db.execute(
        select(func.sum(Order.total_cents))
        .select_from(Order)
        .where(Order.order_date >= last_30d_cutoff)
    )
    last_30d_revenue_cents: int = int(last_30d_result.scalar_one() or 0)
    last_30d_revenue_tl: float = last_30d_revenue_cents / 100.0

    nakit_omru_gun: int = max(
        15, min(90, round(last_30d_revenue_tl / _ASSUMED_DAILY_OVERHEAD_TL))
    )

    # ------------------------------------------------------------------
    # 5. Bereket Skoru
    # ------------------------------------------------------------------
    ortalama_sepet_tl: float = avg_basket_cents / 100.0
    bereket = _compute_bereket(
        nakit_omru_gun=nakit_omru_gun,
        kritik_stok_sayisi=critical_stock_count,
        iade_orani=iade_orani,
        ortalama_sepet_tl=ortalama_sepet_tl,
        toplam_satis_adedi=order_count,
    )

    log.info(
        "ana_panel.kpis_built",
        period=period,
        order_count=order_count,
        total_revenue_cents=total_revenue_cents,
        iade_orani=round(iade_orani, 2),
        critical_stock_count=critical_stock_count,
        nakit_omru_gun=nakit_omru_gun,
        genel_skor=bereket.genel,
    )

    return DashboardKPIs(
        period=period,
        total_revenue_cents=total_revenue_cents,
        order_count=order_count,
        avg_basket_cents=avg_basket_cents,
        return_rate=round(iade_orani, 2),
        critical_stock_count=critical_stock_count,
        nakit_omru_gun=nakit_omru_gun,
        bereket=bereket,
    )
