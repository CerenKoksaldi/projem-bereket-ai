"""Finans Merkezi service.

Computes financial aggregates for the dashboard: revenue, refunds, COGS,
gross profit, profit margin, AOV. Period-aware (7d / 30d / all).

Phase 17 additions:
  - _build_commission_rate_map: single SQL to get weighted avg commission rate
    per product_id (sale_count_30d-weighted across all marketplace listings).
  - compute_product_finance_breakdown: per-product P&L with commission.
  - compute_finance_overview updated to include total_commission_cents.
"""

from __future__ import annotations

import datetime as dt
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.fixed_expense import FixedExpense
from app.db.models.marketplace import MarketplaceAccount, MarketplaceListing
from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.schemas.finance import (
    FinanceOverview,
    IdleCapitalSummary,
    IdleProduct,
    ProductFinanceBreakdown,
    ProductFinanceBreakdownItem,
)
from app.services.stock_assistant import _compute_velocity_map

_PERIOD_LABELS: dict[str, str] = {
    "7d": "Son 7 Gün",
    "30d": "Son 30 Gün",
    "all": "Tüm Zamanlar",
}

_STATUS_YILDIZ = "yildiz"
_STATUS_SAGLIKLI = "saglikli"
_STATUS_MARJI_DUSUK = "marji_dusuk"
_STATUS_ZARARINA = "zararina"


def _period_cutoff(period: str) -> datetime | None:
    now = datetime.now(UTC)
    if period == "7d":
        return now - timedelta(days=7)
    if period == "30d":
        return now - timedelta(days=30)
    return None


def _classify_status(profit_margin_pct: float, units_sold: int) -> str:
    """Map (margin, units_sold) to a Turkish status label.

    Thresholds (spec Phase 17):
      margin >= 25% AND units_sold >= 5 → "yildiz"
      margin >= 10%                     → "saglikli"
      margin >  0%                      → "marji_dusuk"
      margin <= 0%                      → "zararina"
    """
    if profit_margin_pct >= 25.0 and units_sold >= 5:
        return _STATUS_YILDIZ
    if profit_margin_pct >= 10.0:
        return _STATUS_SAGLIKLI
    if profit_margin_pct > 0.0:
        return _STATUS_MARJI_DUSUK
    return _STATUS_ZARARINA


async def _build_commission_rate_map(db: AsyncSession) -> dict[int, float]:
    """Return {product_id: weighted_avg_commission_rate} for all products.

    Weighted average is computed as:
        SUM(listing.sale_count_30d * account.commission_rate)
        / SUM(listing.sale_count_30d)

    If a product has no listings or all sale_count_30d are 0, it maps to 0.0.
    One SQL round-trip for all products.
    """
    query = (
        select(
            MarketplaceListing.product_id,
            func.sum(
                MarketplaceListing.sale_count_30d * MarketplaceAccount.commission_rate
            ).label("weighted_sum"),
            func.sum(MarketplaceListing.sale_count_30d).label("total_count"),
        )
        .join(
            MarketplaceAccount,
            MarketplaceAccount.id == MarketplaceListing.marketplace_id,
        )
        .group_by(MarketplaceListing.product_id)
    )
    rows = (await db.execute(query)).all()

    rate_map: dict[int, float] = {}
    for product_id, weighted_sum, total_count in rows:
        if total_count and total_count > 0:
            rate_map[int(product_id)] = float(weighted_sum) / float(total_count)
        else:
            rate_map[int(product_id)] = 0.0
    return rate_map


async def compute_finance_overview(
    db: AsyncSession, period: str, profile_id: int = 1
) -> FinanceOverview:
    cutoff = _period_cutoff(period)

    # 1. Gross revenue + order count (excluding canceled)
    order_query = select(
        func.count(Order.id),
        func.coalesce(func.sum(Order.total_cents), 0),
    ).where(Order.status != "iptal")
    if cutoff is not None:
        order_query = order_query.where(Order.order_date >= cutoff)
    order_row = (await db.execute(order_query)).one()
    order_count: int = int(order_row[0] or 0)
    gross_revenue: int = int(order_row[1] or 0)

    # 2. Refund total (returns within period)
    refund_query = select(func.coalesce(func.sum(ReturnItem.refund_amount_cents), 0))
    if cutoff is not None:
        refund_query = refund_query.where(ReturnItem.return_date >= cutoff)
    refund_total: int = int((await db.execute(refund_query)).scalar_one() or 0)

    # 3. COGS — sum(order_items.quantity × products.cost_cents) for period orders
    cogs_query = (
        select(func.coalesce(func.sum(OrderItem.quantity * Product.cost_cents), 0))
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .where(Order.status != "iptal")
    )
    if cutoff is not None:
        cogs_query = cogs_query.where(Order.order_date >= cutoff)
    cogs_cents: int = int((await db.execute(cogs_query)).scalar_one() or 0)

    # 4. Marketplace commission — build weighted rate map, then apply to period items
    rate_map = await _build_commission_rate_map(db)

    items_query = (
        select(
            OrderItem.product_id,
            func.sum(OrderItem.quantity * OrderItem.unit_price_cents).label("item_gross"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.status != "iptal")
        .group_by(OrderItem.product_id)
    )
    if cutoff is not None:
        items_query = items_query.where(Order.order_date >= cutoff)
    item_rows = (await db.execute(items_query)).all()

    total_commission_cents: int = 0
    for product_id, item_gross in item_rows:
        rate = rate_map.get(int(product_id), 0.0)
        total_commission_cents += round(float(item_gross or 0) * rate)

    # 5. Derived values (net_revenue now subtracts commission)
    net_revenue = gross_revenue - refund_total - total_commission_cents
    gross_profit = net_revenue - cogs_cents
    profit_margin = (gross_profit / net_revenue) if net_revenue > 0 else 0.0
    avg_basket_cents = round(gross_revenue / order_count) if order_count > 0 else 0

    # 6. Return rate (global, matching ana_panel)
    all_orders_count = int(
        (await db.execute(select(func.count()).select_from(Order))).scalar_one()
    )
    all_returns_count = int(
        (await db.execute(select(func.count()).select_from(ReturnItem))).scalar_one()
    )
    return_rate = (
        (all_returns_count / all_orders_count * 100.0) if all_orders_count > 0 else 0.0
    )

    # 7. Aktif profilin sabit aylık giderleri (Faz 1)
    fixed_expense_query = select(
        func.coalesce(func.sum(FixedExpense.monthly_amount_cents), 0)
    ).where(
        FixedExpense.business_profile_id == profile_id,
        FixedExpense.is_active == True,  # noqa: E712
    )
    fixed_expenses_cents: int = int(
        (await db.execute(fixed_expense_query)).scalar_one() or 0
    )
    net_profit_after_fixed = gross_profit - fixed_expenses_cents

    return FinanceOverview(
        period=period,
        gross_revenue_cents=gross_revenue,
        refund_total_cents=refund_total,
        net_revenue_cents=net_revenue,
        cogs_cents=cogs_cents,
        gross_profit_cents=gross_profit,
        profit_margin=round(profit_margin, 4),
        avg_basket_cents=avg_basket_cents,
        order_count=order_count,
        return_rate=round(return_rate, 2),
        total_commission_cents=total_commission_cents,
        fixed_expenses_cents=fixed_expenses_cents,
        net_profit_after_fixed_cents=net_profit_after_fixed,
    )


async def compute_product_finance_breakdown(
    db: AsyncSession, period: str = "30d", profile_id: int = 1
) -> ProductFinanceBreakdown:
    """Return per-product P&L breakdown with marketplace commission.

    Net profit formula:
        gross_revenue - cogs - marketplace_commission
    Margin = (net_profit / gross_revenue) * 100, clamped to 0 when gross = 0.
    """
    cutoff = _period_cutoff(period)

    # Build commission rate map (all products, one SQL)
    rate_map = await _build_commission_rate_map(db)

    # Per-product aggregates from order items — scoped to active profile
    product_agg_query = (
        select(
            OrderItem.product_id,
            Product.name.label("product_name"),
            Product.category.label("category"),
            Product.cost_cents.label("cost_cents"),
            func.sum(OrderItem.quantity).label("units_sold"),
            func.sum(OrderItem.quantity * OrderItem.unit_price_cents).label("gross_revenue"),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Product, Product.id == OrderItem.product_id)
        .where(Order.status != "iptal", Order.business_profile_id == profile_id)
        .group_by(
            OrderItem.product_id,
            Product.name,
            Product.category,
            Product.cost_cents,
        )
    )
    if cutoff is not None:
        product_agg_query = product_agg_query.where(Order.order_date >= cutoff)

    rows = (await db.execute(product_agg_query)).all()

    items: list[ProductFinanceBreakdownItem] = []
    for row in rows:
        product_id = int(row.product_id)
        product_name = str(row.product_name)
        category = str(row.category) if row.category else None
        cost_cents_unit = int(row.cost_cents or 0)
        units_sold = int(row.units_sold or 0)
        gross_revenue = int(row.gross_revenue or 0)

        cogs = units_sold * cost_cents_unit
        rate = rate_map.get(product_id, 0.0)
        commission = round(float(gross_revenue) * rate)

        gross_profit = gross_revenue - cogs
        net_profit = gross_revenue - cogs - commission

        if gross_revenue > 0:
            margin_pct = round((net_profit / gross_revenue) * 100.0, 2)
        else:
            margin_pct = 0.0

        status = _classify_status(margin_pct, units_sold)

        items.append(
            ProductFinanceBreakdownItem(
                product_id=product_id,
                product_name=product_name,
                category=category,
                units_sold=units_sold,
                gross_revenue_cents=gross_revenue,
                cogs_cents=cogs,
                marketplace_commission_cents=commission,
                gross_profit_cents=gross_profit,
                net_profit_cents=net_profit,
                profit_margin_pct=margin_pct,
                status=status,
            )
        )

    # Sort and slice
    top_earners = sorted(items, key=lambda x: x.net_profit_cents, reverse=True)[:10]
    loss_leaders = sorted(items, key=lambda x: x.net_profit_cents)[:10]

    period_label = _PERIOD_LABELS.get(period, period)

    return ProductFinanceBreakdown(
        period_label=period_label,
        total_products_sold=len(items),
        top_earners=top_earners,
        loss_leaders=loss_leaders,
    )


def _suggested_discount(days_of_supply: float) -> int:
    """Map days-of-supply to a discount percentage bucket.

    >= 180 days → 25 %
    >= 90 days  → 15 %
    otherwise   → 10 % (slow mover but not extreme)
    """
    if days_of_supply >= 180:
        return 25
    if days_of_supply >= 90:
        return 15
    return 10


async def compute_idle_capital(
    db: AsyncSession,
    slow_threshold_days: int = 60,
    _today: dt.date | None = None,
    profile_id: int = 1,
) -> IdleCapitalSummary:
    """Stoğa bağlı atıl sermaye analizi.

    Slow mover kriterleri (her ikisi de sağlanmalı):
      - days_of_supply > 30  (30 günde eritilemeyen stok)
      - days_since_last_sale > slow_threshold_days  (ya da hiç satılmamış)

    suggested_discount_pct:
      - days_of_supply >= 180 → 25 %
      - days_of_supply >= 90  → 15 %
      - diğer slow mover      → 10 %

    _today is an optional test-seam; production always uses UTC today.
    """
    today: dt.date = _today if _today is not None else datetime.now(UTC).date()

    # 1. Tüm aktif ürünleri çek (stock_quantity > 0) — aktif profile'a göre
    products_result = await db.execute(
        select(Product).where(Product.stock_quantity > 0, Product.business_profile_id == profile_id)
    )
    products = list(products_result.scalars().all())

    # 2. Günlük satış hızı map'i (_compute_velocity_map reuse)
    velocity_map = await _compute_velocity_map(db, profile_id)

    # 3. Her ürün için son satış tarihini bul (profile kapsamında, tek SQL)
    last_sale_result = await db.execute(
        select(
            OrderItem.product_id,
            func.max(Order.order_date).label("last_order_date"),
        )
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.business_profile_id == profile_id)
        .group_by(OrderItem.product_id)
    )
    last_sale_map: dict[int, dt.date] = {}
    for pid, last_date in last_sale_result.all():
        if last_date is not None:
            # order_date may be a datetime or a date depending on the dialect
            if isinstance(last_date, datetime):
                last_sale_map[int(pid)] = last_date.date()
            elif isinstance(last_date, dt.date):
                last_sale_map[int(pid)] = last_date
            else:
                # SQLite may return a string "YYYY-MM-DD HH:MM:SS"
                last_sale_map[int(pid)] = dt.date.fromisoformat(str(last_date)[:10])

    # 4. Per-product analysis
    total_inventory_value_cents: int = 0
    slow_movers_locked_cents: int = 0
    all_idle: list[IdleProduct] = []

    for p in products:
        pid = int(p.id)
        stock = int(p.stock_quantity)
        cost = int(p.cost_cents or 0)
        locked = stock * cost
        total_inventory_value_cents += locked

        velocity = velocity_map.get(pid, 0.0)
        days_of_supply: float = (stock / velocity) if velocity > 0 else float("inf")

        last_sale_date = last_sale_map.get(pid)
        if last_sale_date is None:
            days_since_last_sale = 9999
        else:
            days_since_last_sale = (today - last_sale_date).days

        # Slow mover gate
        dos_exceeds_30 = days_of_supply > 30
        stale_enough = days_since_last_sale > slow_threshold_days
        is_slow = dos_exceeds_30 and stale_enough

        if is_slow:
            # For discount calculation use a capped finite value for inf
            effective_dos = days_of_supply if days_of_supply != float("inf") else 9999.0
            discount_pct = _suggested_discount(effective_dos)
            slow_movers_locked_cents += locked
            all_idle.append(
                IdleProduct(
                    product_id=pid,
                    product_name=p.name,
                    category=p.category if p.category else None,
                    stock_quantity=stock,
                    cost_per_unit_cents=cost,
                    locked_cents=locked,
                    days_since_last_sale=days_since_last_sale,
                    suggested_discount_pct=discount_pct,
                )
            )

    # 5. Derived summary values
    active_inventory_cents = total_inventory_value_cents - slow_movers_locked_cents
    if total_inventory_value_cents > 0:
        freshness_ratio = round(active_inventory_cents / total_inventory_value_cents, 4)
    else:
        freshness_ratio = 1.0

    # Sort by locked_cents DESC, top 10
    top_slow = sorted(all_idle, key=lambda x: x.locked_cents, reverse=True)[:10]

    return IdleCapitalSummary(
        total_inventory_value_cents=total_inventory_value_cents,
        slow_movers_locked_cents=slow_movers_locked_cents,
        active_inventory_cents=active_inventory_cents,
        freshness_ratio=freshness_ratio,
        slow_movers=top_slow,
        total_sku_count=len(products),
        slow_sku_count=len(all_idle),
    )
