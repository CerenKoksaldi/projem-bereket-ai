"""Öngörü Merkezi (Forecast Center) service.

Six forecast capabilities:
  - Demand forecast for a single SKU (30-day horizon, dampened trend)
  - Stockout risk list (all products sorted by days until stockout)
  - Customer churn risk list (customers with no recent orders)
  - Cash flow projection (60-day cumulative)
  - Safety stock & reorder point for all products
  - 12-month annual forecast for a single SKU
"""

from __future__ import annotations

import calendar
import datetime
import math
import statistics
from collections import defaultdict

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.schemas.forecast import (
    AnnualForecast,
    CashFlowPoint,
    CashFlowProjection,
    CustomerChurnItem,
    CustomerChurnList,
    DemandForecast,
    ForecastPoint,
    MonthlyForecastPoint,
    SafetyStockItem,
    SafetyStockList,
    StockoutRiskItem,
    StockoutRiskList,
)
from app.services.stock_assistant import _compute_velocity_map
from app.services.finance import compute_finance_overview

_VELOCITY_WINDOW_DAYS = 30

# Z-score for 95% service level (normal distribution)
_Z_95 = 1.645

# Demo seasonality pattern for candle/home fragrance products
# (Kış ayları yüksek, yaz ayları düşük)
_DEMO_SEASONALITY: dict[int, float] = {
    1: 1.4,   # Ocak — kış
    2: 1.2,   # Şubat
    3: 1.0,   # Mart
    4: 0.9,   # Nisan
    5: 0.9,   # Mayıs
    6: 0.7,   # Haziran — yaz
    7: 0.7,   # Temmuz — yaz
    8: 0.7,   # Ağustos — yaz
    9: 0.9,   # Eylül
    10: 1.1,  # Ekim
    11: 1.4,  # Kasım — kış
    12: 1.4,  # Aralık — kış
}


async def compute_demand_forecast(
    db: AsyncSession,
    product_id: int,
    horizon_days: int = 30,
    profile_id: int = 1,
) -> DemandForecast:
    """30-day demand forecast for a single SKU.

    Algorithm:
    - Pull last 60 days of OrderItem.quantity for this product (joined to Order.order_date).
    - Compute daily average for recent 30d vs previous 30d → trend_pct.
    - For each future day in horizon: predicted = daily_avg_recent * (1 + trend_pct * 0.3) [dampened trend].
    - Weekend factor: Sat/Sun = predicted * 1.25; weekday = predicted * 0.95.
    - Confidence band: lower = predicted * 0.80, upper = predicted * 1.20.
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff_60d = now - datetime.timedelta(days=60)
    cutoff_30d = now - datetime.timedelta(days=30)

    # Fetch product name — scoped to profile
    product_row = (
        await db.execute(
            select(Product.name).where(
                Product.id == product_id,
                Product.business_profile_id == profile_id,
            )
        )
    ).first()
    product_name = product_row[0] if product_row else f"Ürün #{product_id}"

    # Pull last 60 days of quantities per day — scoped to profile via Order
    rows = (
        await db.execute(
            select(
                func.date(Order.order_date).label("sale_date"),
                func.sum(OrderItem.quantity).label("qty"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(OrderItem.product_id == product_id)
            .where(Order.order_date >= cutoff_60d)
            .where(Order.status != "iptal")
            .where(Order.business_profile_id == profile_id)
            .group_by(func.date(Order.order_date))
        )
    ).all()

    # Map date-string → qty
    daily_qty: dict[str, float] = {str(r.sale_date): float(r.qty or 0) for r in rows}

    # Build two 30-day windows
    prev_total = 0.0
    recent_total = 0.0

    for i in range(60):
        day = (now - datetime.timedelta(days=60 - i)).date()
        qty = daily_qty.get(day.isoformat(), 0.0)
        if i < 30:
            prev_total += qty
        else:
            recent_total += qty

    daily_avg_prev = prev_total / 30.0
    daily_avg_recent = recent_total / 30.0

    # trend_pct: % change of recent 30d vs previous 30d
    if daily_avg_prev > 0:
        trend_pct = (daily_avg_recent - daily_avg_prev) / daily_avg_prev
    else:
        trend_pct = 0.0

    # Dampened base rate
    base_rate = daily_avg_recent * (1.0 + trend_pct * 0.3)
    if base_rate < 0:
        base_rate = 0.0

    # Generate horizon points
    points: list[ForecastPoint] = []
    for day_offset in range(1, horizon_days + 1):
        future_date = (now + datetime.timedelta(days=day_offset)).date()
        weekday = future_date.weekday()  # Mon=0, Sun=6
        if weekday >= 5:  # Saturday or Sunday
            predicted = base_rate * 1.25
        else:
            predicted = base_rate * 0.95

        points.append(
            ForecastPoint(
                date=future_date.isoformat(),
                predicted_units=round(predicted, 1),
                lower_bound=round(predicted * 0.80, 1),
                upper_bound=round(predicted * 1.20, 1),
            )
        )

    total_predicted_units = int(sum(p.predicted_units for p in points))

    return DemandForecast(
        product_id=product_id,
        product_name=product_name,
        horizon_days=horizon_days,
        daily_avg_last_30d=round(daily_avg_recent, 2),
        trend_pct=round(trend_pct, 4),
        points=points,
        total_predicted_units=total_predicted_units,
    )


async def compute_stockout_risk(
    db: AsyncSession,
    threshold_days: int = 14,
    profile_id: int = 1,
) -> StockoutRiskList:
    """Sort products by days_until_stockout ascending.

    Algorithm:
    - Use _compute_velocity_map(db) from stock_assistant.
    - For each product: days = stock / velocity if velocity > 0 else None.
    - severity: "yüksek" if days < 7 (or stock < 5); "orta" if days < 14; else "düşük".
    - Only include items with stock_quantity > 0 OR days < 14.
    - Return top 15 by ascending days (None last).
    """
    velocity_map = await _compute_velocity_map(db, profile_id)

    products_result = await db.execute(
        select(Product).where(
            Product.is_active.is_(True),
            Product.business_profile_id == profile_id,
        )
    )
    products = list(products_result.scalars().all())

    items: list[StockoutRiskItem] = []
    for p in products:
        velocity = velocity_map.get(int(p.id), 0.0)
        stock = int(p.stock_quantity)

        if velocity > 0:
            days_until_stockout: float | None = float(stock) / velocity
        else:
            days_until_stockout = None

        # Filter: skip items already at 0 with no movement
        if stock == 0 and (days_until_stockout is None):
            continue
        # Include items with stock > 0 OR days < threshold_days
        if stock == 0 and days_until_stockout is not None and days_until_stockout >= threshold_days:
            continue

        # Severity
        if days_until_stockout is not None and days_until_stockout < 7 or stock < 5:
            severity = "yüksek"
        elif days_until_stockout is not None and days_until_stockout < 14:
            severity = "orta"
        else:
            severity = "düşük"

        items.append(
            StockoutRiskItem(
                product_id=int(p.id),
                name=p.name,
                category=p.category,
                current_stock=stock,
                daily_velocity=round(velocity, 3),
                days_until_stockout=round(days_until_stockout, 1) if days_until_stockout is not None else None,
                severity=severity,
            )
        )

    # Sort: items with days_until_stockout ascending; None last
    items.sort(
        key=lambda x: (x.days_until_stockout is None, x.days_until_stockout or 0.0)
    )
    items = items[:15]

    high_count = sum(1 for i in items if i.severity == "yüksek")
    medium_count = sum(1 for i in items if i.severity == "orta")

    return StockoutRiskList(items=items, high_count=high_count, medium_count=medium_count)


async def predict_churn_risk(
    db: AsyncSession,
    min_orders: int = 2,
    profile_id: int = 1,
) -> CustomerChurnList:
    """Customers who placed >=min_orders historically but haven't ordered recently.

    Algorithm:
    - Group orders by customer_id (use customer_email as fallback display field).
    - risk_score = min(100, int(100 * days_since_last / max(avg_days_between * 2, 14))).
    - Only include customers with total_orders >= min_orders AND days_since_last >= 30.
    - high_risk_count = items where risk_score >= 70.
    - Return top 15 sorted by risk_score desc.
    """
    now = datetime.datetime.now(datetime.timezone.utc)

    rows = (
        await db.execute(
            select(
                Order.customer_id,
                Order.customer_email,
                func.count(Order.id).label("total_orders"),
                func.coalesce(func.sum(Order.total_cents), 0).label("total_spent"),
                func.max(Order.order_date).label("last_order_date"),
                func.min(Order.order_date).label("first_order_date"),
            )
            .where(Order.status != "iptal", Order.business_profile_id == profile_id)
            .group_by(Order.customer_id, Order.customer_email)
            .having(func.count(Order.id) >= min_orders)
        )
    ).all()

    items: list[CustomerChurnItem] = []
    for row in rows:
        total_orders = int(row.total_orders)
        total_spent = int(row.total_spent or 0)

        # Handle both datetime and string types from SQLite vs PostgreSQL
        last_order_date = row.last_order_date
        first_order_date = row.first_order_date

        if isinstance(last_order_date, str):
            last_order_date = datetime.datetime.fromisoformat(last_order_date)
        if isinstance(first_order_date, str):
            first_order_date = datetime.datetime.fromisoformat(first_order_date)

        # Make tz-aware for comparison
        if last_order_date.tzinfo is None:
            last_order_date = last_order_date.replace(tzinfo=datetime.timezone.utc)
        if first_order_date.tzinfo is None:
            first_order_date = first_order_date.replace(tzinfo=datetime.timezone.utc)

        days_since_last = (now - last_order_date).days
        if days_since_last < 30:
            continue

        span_days = (last_order_date - first_order_date).days
        avg_days_between = float(span_days) / max(1, total_orders - 1)

        risk_score = min(100, int(100 * days_since_last / max(avg_days_between * 2, 14)))

        avg_order_value = total_spent // total_orders if total_orders > 0 else 0
        predicted_clv_cents = avg_order_value * total_orders

        items.append(
            CustomerChurnItem(
                customer_id=str(row.customer_id),
                customer_email=str(row.customer_email),
                total_orders=total_orders,
                total_spent_cents=total_spent,
                days_since_last=days_since_last,
                avg_days_between_orders=round(avg_days_between, 1),
                predicted_clv_cents=predicted_clv_cents,
                risk_score=risk_score,
            )
        )

    items.sort(key=lambda x: x.risk_score, reverse=True)
    items = items[:15]

    high_risk_count = sum(1 for i in items if i.risk_score >= 70)

    return CustomerChurnList(items=items, high_risk_count=high_risk_count)


async def cashflow_forecast(
    db: AsyncSession,
    horizon_days: int = 60,
    starting_balance_cents: int | None = None,
    profile_id: int = 1,
) -> CashFlowProjection:
    """60-day cumulative cash flow projection.

    Algorithm:
    - Last 30 days actual: daily_revenue, daily_returns, daily_cogs.
    - daily_avg_in = (sum daily_revenue - sum daily_returns) / 30
    - daily_avg_out = total COGS / 30 (from finance overview)
    - starting_balance default = gross_profit_cents from 30d overview (proxy for cash on hand)
    - Weekend boost: Sat/Sun in = 1.20x, weekday in = 0.95x.
    - is_danger = cumulative_cents < (starting_balance * 0.2)
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff_30d = now - datetime.timedelta(days=30)

    # 1. Revenue over last 30 days (excluding canceled) — scoped to profile
    revenue_result = (
        await db.execute(
            select(func.coalesce(func.sum(Order.total_cents), 0))
            .where(Order.status != "iptal")
            .where(Order.order_date >= cutoff_30d)
            .where(Order.business_profile_id == profile_id)
        )
    ).scalar_one()
    total_revenue_30d = int(revenue_result or 0)

    # 2. Returns refund sum over last 30 days — scoped to profile
    from app.db.models.return_item import ReturnItem
    refund_result = (
        await db.execute(
            select(func.coalesce(func.sum(ReturnItem.refund_amount_cents), 0))
            .where(ReturnItem.return_date >= cutoff_30d.date())
            .where(ReturnItem.business_profile_id == profile_id)
        )
    ).scalar_one()
    total_refunds_30d = int(refund_result or 0)

    # 3. Get COGS from finance overview (30d period) — scoped to profile
    overview = await compute_finance_overview(db, "30d", profile_id=profile_id)
    total_cogs_30d = overview.cogs_cents

    # 4. Determine starting balance
    if starting_balance_cents is None:
        starting_balance_cents = overview.gross_profit_cents
        # Ensure starting balance is at least 0
        if starting_balance_cents < 0:
            starting_balance_cents = 0

    # 5. Daily averages
    daily_avg_in = (total_revenue_30d - total_refunds_30d) / 30.0
    daily_avg_out = total_cogs_30d / 30.0

    if daily_avg_in < 0:
        daily_avg_in = 0.0
    if daily_avg_out < 0:
        daily_avg_out = 0.0

    # 6. Danger threshold: 20% of starting balance
    danger_threshold = starting_balance_cents * 0.2

    # 7. Generate projection points
    points: list[CashFlowPoint] = []
    cumulative_cents = starting_balance_cents
    total_in = 0
    total_out = 0
    first_danger_date: str | None = None

    for day_offset in range(1, horizon_days + 1):
        future_date = (now + datetime.timedelta(days=day_offset)).date()
        weekday = future_date.weekday()  # Mon=0, Sun=6

        if weekday >= 5:  # Sat/Sun
            day_in = int(daily_avg_in * 1.20)
        else:
            day_in = int(daily_avg_in * 0.95)

        day_out = int(daily_avg_out)

        cumulative_cents = cumulative_cents + day_in - day_out
        total_in += day_in
        total_out += day_out

        is_danger = cumulative_cents < danger_threshold

        if is_danger and first_danger_date is None:
            first_danger_date = future_date.isoformat()

        points.append(
            CashFlowPoint(
                date=future_date.isoformat(),
                daily_in_cents=day_in,
                daily_out_cents=day_out,
                cumulative_cents=cumulative_cents,
                is_danger=is_danger,
            )
        )

    end_balance_cents = cumulative_cents

    return CashFlowProjection(
        horizon_days=horizon_days,
        starting_balance_cents=starting_balance_cents,
        points=points,
        total_in_cents=total_in,
        total_out_cents=total_out,
        end_balance_cents=end_balance_cents,
        first_danger_date=first_danger_date,
    )


# ---------------------------------------------------------------------------
# Safety stock helpers
# ---------------------------------------------------------------------------


async def _compute_daily_sales_last_30d(
    db: AsyncSession, product_id: int, profile_id: int = 1
) -> list[float]:
    """Return a 30-element list of daily sales quantities (0 for days with no sale).

    The list covers days [today-30, today-1] inclusive (30 values).
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff_30d = now - datetime.timedelta(days=30)

    rows = (
        await db.execute(
            select(
                func.date(Order.order_date).label("sale_date"),
                func.sum(OrderItem.quantity).label("qty"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(OrderItem.product_id == product_id)
            .where(Order.order_date >= cutoff_30d)
            .where(Order.status != "iptal")
            .where(Order.business_profile_id == profile_id)
            .group_by(func.date(Order.order_date))
        )
    ).all()

    daily_qty: dict[str, float] = {str(r.sale_date): float(r.qty or 0) for r in rows}

    result: list[float] = []
    for i in range(30):
        day = (now - datetime.timedelta(days=30 - i)).date()
        result.append(daily_qty.get(day.isoformat(), 0.0))

    return result


async def _compute_seasonality_factors(
    db: AsyncSession, product_id: int, profile_id: int = 1
) -> dict[int, float]:
    """Son 12 ayın aylık satışlarından sezonsallık çarpanları üret.

    Döndürülen dict: ay numarası (1-12) → çarpan.

    Algoritma:
    - Son 365 günün sipariş verisini çek.
    - Her ay için sum(quantity).
    - Yıllık ortalama = toplam / 12.
    - factor[month] = month_sum / annual_avg  (clamp: 0.3 - 3.0).
    - Eğer toplam veri < 60 gün: sadece demo pattern döndür.
    - Gerçek veriyle demo pattern ağırlıklı ortalama:
        real_weight = min(total_days / 365, 1.0)
        final = real_weight * real_factor + (1 - real_weight) * demo_factor
    """
    now = datetime.datetime.now(datetime.timezone.utc)
    cutoff_365d = now - datetime.timedelta(days=365)

    # En erken sipariş tarihini bul (kaç günlük veri var?)
    earliest_row = (
        await db.execute(
            select(func.min(Order.order_date))
            .join(OrderItem, OrderItem.order_id == Order.id)
            .where(OrderItem.product_id == product_id)
            .where(Order.order_date >= cutoff_365d)
            .where(Order.status != "iptal")
            .where(Order.business_profile_id == profile_id)
        )
    ).scalar_one_or_none()

    if earliest_row is not None:
        if isinstance(earliest_row, str):
            earliest_row = datetime.datetime.fromisoformat(earliest_row)
        if earliest_row.tzinfo is None:
            earliest_row = earliest_row.replace(tzinfo=datetime.timezone.utc)
        total_days = (now - earliest_row).days
    else:
        total_days = 0

    # Aylık satışları topla
    month_rows = (
        await db.execute(
            select(
                func.strftime("%m", Order.order_date).label("month_num"),
                func.sum(OrderItem.quantity).label("qty"),
            )
            .join(Order, Order.id == OrderItem.order_id)
            .where(OrderItem.product_id == product_id)
            .where(Order.order_date >= cutoff_365d)
            .where(Order.status != "iptal")
            .where(Order.business_profile_id == profile_id)
            .group_by(func.strftime("%m", Order.order_date))
        )
    ).all()

    # Aylık satış map (ay numarası int → toplam)
    monthly_sales: dict[int, float] = {}
    for row in month_rows:
        try:
            month_num = int(row.month_num)
            monthly_sales[month_num] = float(row.qty or 0)
        except (ValueError, TypeError):
            pass

    total_sold = sum(monthly_sales.values())
    annual_avg = total_sold / 12.0 if total_sold > 0 else 0.0

    # Gerçek veriden factor hesapla
    real_factors: dict[int, float] = {}
    if annual_avg > 0:
        months_with_data = list(monthly_sales.keys())
        avg_known = sum(monthly_sales.values()) / max(len(months_with_data), 1)
        for m in range(1, 13):
            raw = monthly_sales.get(m, avg_known) / annual_avg
            real_factors[m] = max(0.3, min(3.0, raw))
    else:
        for m in range(1, 13):
            real_factors[m] = 1.0

    # Ağırlıklı ortalama: gerçek veri ağırlığı
    real_weight = min(total_days / 365.0, 1.0) if total_days >= 60 else 0.0

    final_factors: dict[int, float] = {}
    for m in range(1, 13):
        demo_f = _DEMO_SEASONALITY[m]
        real_f = real_factors[m]
        blended = real_weight * real_f + (1.0 - real_weight) * demo_f
        final_factors[m] = max(0.3, min(3.0, blended))

    return final_factors


# ---------------------------------------------------------------------------
# Safety stock computation
# ---------------------------------------------------------------------------


async def compute_safety_stock(
    db: AsyncSession,
    lead_time_days: int = 7,
    service_level: float = 0.95,
    profile_id: int = 1,
) -> SafetyStockList:
    """Tüm ürünler için safety stock ve reorder point hesapla.

    Safety stock formülü (normal dağılım, Z=1.645 for 95%):
      SS = Z * std_daily_demand * sqrt(lead_time_days)
      reorder_point = (avg_daily_demand * lead_time_days) + SS

    std_daily_demand: son 30 günün günlük satış verisinin std sapması.
    (satış olmayan günler 0 dahil)

    Status:
      - current_stock <= reorder_point              → "ACIL"
      - current_stock <= reorder_point * 1.5        → "yakinda_siparis"
      - diğer                                       → "yeterli"

    Sıralama: ACIL önce, sonra yakinda_siparis, sonra yeterli.
    """
    products_result = await db.execute(
        select(Product).where(
            Product.is_active.is_(True),
            Product.business_profile_id == profile_id,
        )
    )
    products = list(products_result.scalars().all())

    items: list[SafetyStockItem] = []

    for p in products:
        pid = int(p.id)
        current_stock = int(p.stock_quantity)

        daily_sales = await _compute_daily_sales_last_30d(db, pid, profile_id)

        avg_daily = statistics.mean(daily_sales) if daily_sales else 0.0

        if len(daily_sales) >= 2:
            std_daily = statistics.stdev(daily_sales)
        else:
            std_daily = 0.0

        # Safety stock = Z * σ * sqrt(lead_time)
        ss = _Z_95 * std_daily * math.sqrt(lead_time_days)
        safety_stock_units = max(0, round(ss))

        reorder_point = round(avg_daily * lead_time_days) + safety_stock_units

        # Days of supply
        if avg_daily > 0:
            days_of_supply = current_stock / avg_daily
        else:
            days_of_supply = float("inf")

        # Status
        if current_stock <= reorder_point:
            status = "ACIL"
        elif current_stock <= reorder_point * 1.5:
            status = "yakinda_siparis"
        else:
            status = "yeterli"

        items.append(
            SafetyStockItem(
                product_id=pid,
                product_name=p.name,
                current_stock=current_stock,
                avg_daily_demand=round(avg_daily, 3),
                std_daily_demand=round(std_daily, 3),
                safety_stock_units=safety_stock_units,
                reorder_point=reorder_point,
                lead_time_days=lead_time_days,
                service_level=service_level,
                days_of_supply=round(days_of_supply, 1) if days_of_supply != float("inf") else 9999.0,
                status=status,
            )
        )

    # Sırala: ACIL önce, yakinda_siparis ortada, yeterli sonda
    _status_order = {"ACIL": 0, "yakinda_siparis": 1, "yeterli": 2}
    items.sort(key=lambda x: (_status_order.get(x.status, 9), x.reorder_point - x.current_stock))

    return SafetyStockList(
        items=items,
        lead_time_days=lead_time_days,
        service_level=service_level,
    )


# ---------------------------------------------------------------------------
# Annual (12-month) forecast
# ---------------------------------------------------------------------------


async def compute_annual_forecast(
    db: AsyncSession,
    product_id: int,
    profile_id: int = 1,
) -> AnnualForecast:
    """12 aylık tahmin.

    base_daily = son 30g ortalama (compute_demand_forecast mantığından)
    seasonality = _compute_seasonality_factors(db, product_id)

    Başlangıç ayı: datetime.now().replace(day=1) + 1 ay
    12 ay ilerle:
      forecasted_units = int(base_daily * days_in_month * seasonality_factor)
      lower_bound      = int(forecasted_units * 0.8)
      upper_bound      = int(forecasted_units * 1.2)

    peak_month: max forecasted_units olan ay.
    annual_total_units = sum(forecasted_units).
    """
    # Ürün varlık kontrolü — scoped to profile
    product_row = (
        await db.execute(
            select(Product.name).where(
                Product.id == product_id,
                Product.business_profile_id == profile_id,
            )
        )
    ).first()
    if product_row is None:
        raise HTTPException(status_code=404, detail=f"Ürün bulunamadı: product_id={product_id}")

    product_name = product_row[0]

    # Son 30 günlük ortalama
    daily_sales = await _compute_daily_sales_last_30d(db, product_id, profile_id)
    base_daily = statistics.mean(daily_sales) if daily_sales else 0.0

    # Sezonsallık faktörleri
    seasonality = await _compute_seasonality_factors(db, product_id, profile_id)

    # 12 aylık projeksiyon
    now = datetime.datetime.now(datetime.timezone.utc)
    # Bir sonraki ayın 1'inden başla
    if now.month == 12:
        start_year = now.year + 1
        start_month = 1
    else:
        start_year = now.year
        start_month = now.month + 1

    points: list[MonthlyForecastPoint] = []
    year = start_year
    month = start_month

    for _ in range(12):
        days_in_month = calendar.monthrange(year, month)[1]
        factor = seasonality.get(month, 1.0)

        forecasted_units = int(base_daily * days_in_month * factor)
        lower_bound = int(forecasted_units * 0.8)
        upper_bound = int(forecasted_units * 1.2)

        points.append(
            MonthlyForecastPoint(
                month=f"{year}-{month:02d}",
                seasonality_factor=round(factor, 3),
                forecasted_units=forecasted_units,
                lower_bound=lower_bound,
                upper_bound=upper_bound,
            )
        )

        # Bir sonraki ay
        if month == 12:
            month = 1
            year += 1
        else:
            month += 1

    annual_total_units = sum(p.forecasted_units for p in points)
    peak_point = max(points, key=lambda p: p.forecasted_units)
    peak_month = peak_point.month

    return AnnualForecast(
        product_id=product_id,
        product_name=product_name,
        points=points,
        annual_total_units=annual_total_units,
        peak_month=peak_month,
        base_daily_avg=round(base_daily, 3),
    )
