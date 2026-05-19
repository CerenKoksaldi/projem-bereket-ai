"""Öngörü Merkezi (Forecast Center) Pydantic schemas."""

from __future__ import annotations

from pydantic import BaseModel


class SafetyStockItem(BaseModel):
    product_id: int
    product_name: str
    current_stock: int
    avg_daily_demand: float      # son 30g ortalama
    std_daily_demand: float      # standart sapma
    safety_stock_units: int      # hesaplanan safety stock
    reorder_point: int           # (avg_daily * lead_time) + safety_stock
    lead_time_days: int          # sabit 7
    service_level: float         # 0.95
    days_of_supply: float        # current_stock / avg_daily (inf eğer 0)
    status: str                  # "yeterli" | "yakinda_siparis" | "ACIL"


class SafetyStockList(BaseModel):
    items: list[SafetyStockItem]
    lead_time_days: int = 7
    service_level: float = 0.95


class MonthlyForecastPoint(BaseModel):
    month: str              # "2026-06"
    seasonality_factor: float
    forecasted_units: int
    lower_bound: int
    upper_bound: int


class AnnualForecast(BaseModel):
    product_id: int
    product_name: str
    points: list[MonthlyForecastPoint]  # 12 ay
    annual_total_units: int
    peak_month: str         # en yüksek talep ayı ("2027-01" gibi)
    base_daily_avg: float   # son 30g günlük ortalama


class ForecastPoint(BaseModel):
    date: str  # "YYYY-MM-DD"
    predicted_units: float
    lower_bound: float
    upper_bound: float


class DemandForecast(BaseModel):
    product_id: int
    product_name: str
    horizon_days: int
    daily_avg_last_30d: float
    trend_pct: float  # % change vs previous 30d
    points: list[ForecastPoint]
    total_predicted_units: int  # sum of predicted_units, rounded


class StockoutRiskItem(BaseModel):
    product_id: int
    name: str
    category: str
    current_stock: int
    daily_velocity: float
    days_until_stockout: float | None  # None if velocity == 0
    severity: str  # "yüksek" | "orta" | "düşük"


class StockoutRiskList(BaseModel):
    items: list[StockoutRiskItem]
    high_count: int
    medium_count: int


class CustomerChurnItem(BaseModel):
    customer_id: str
    customer_email: str
    total_orders: int
    total_spent_cents: int
    days_since_last: int
    avg_days_between_orders: float
    predicted_clv_cents: int  # avg_order_value * historical_order_count
    risk_score: int  # 0-100 (higher = more likely to churn)


class CustomerChurnList(BaseModel):
    items: list[CustomerChurnItem]
    high_risk_count: int


class CashFlowPoint(BaseModel):
    date: str  # "YYYY-MM-DD"
    daily_in_cents: int
    daily_out_cents: int
    cumulative_cents: int
    is_danger: bool  # True when cumulative dips below a danger threshold


class CashFlowProjection(BaseModel):
    horizon_days: int
    starting_balance_cents: int
    points: list[CashFlowPoint]
    total_in_cents: int
    total_out_cents: int
    end_balance_cents: int
    first_danger_date: str | None
