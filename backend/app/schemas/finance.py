from pydantic import BaseModel


class IdleProduct(BaseModel):
    product_id: int
    product_name: str
    category: str | None
    stock_quantity: int
    cost_per_unit_cents: int
    locked_cents: int          # stock_quantity * cost_per_unit_cents
    days_since_last_sale: int  # -1 ise hiç satılmamış (internal sentinel), 9999 when never sold
    suggested_discount_pct: int  # 10-25 arası, velocity'e göre


class IdleCapitalSummary(BaseModel):
    total_inventory_value_cents: int   # TÜM stok * cost
    slow_movers_locked_cents: int      # sadece slow mover'ların değeri
    active_inventory_cents: int        # total - slow_movers
    freshness_ratio: float             # active / total (0-1)
    slow_movers: list[IdleProduct]     # top 10 en büyük atıl stok
    total_sku_count: int               # toplam ürün sayısı
    slow_sku_count: int                # slow mover ürün sayısı


class FinanceOverview(BaseModel):
    period: str
    gross_revenue_cents: int
    refund_total_cents: int
    net_revenue_cents: int
    cogs_cents: int
    gross_profit_cents: int
    profit_margin: float
    avg_basket_cents: int
    order_count: int
    return_rate: float
    total_commission_cents: int = 0
    # Faz 1: Sabit gider entegrasyonu
    # fixed_expenses_cents: aktif profilin aylık sabit giderlerinin toplamı.
    # net_profit_after_fixed_cents: gross_profit - fixed_expenses_cents.
    fixed_expenses_cents: int = 0
    net_profit_after_fixed_cents: int = 0


class ProductFinanceBreakdownItem(BaseModel):
    product_id: int
    product_name: str
    category: str | None
    units_sold: int
    gross_revenue_cents: int
    cogs_cents: int
    marketplace_commission_cents: int
    gross_profit_cents: int
    net_profit_cents: int
    profit_margin_pct: float  # net / gross, 0-100
    status: str  # "yildiz" | "saglikli" | "marji_dusuk" | "zararina"


class ProductFinanceBreakdown(BaseModel):
    period_label: str
    total_products_sold: int
    top_earners: list[ProductFinanceBreakdownItem]  # top 10 by net_profit DESC
    loss_leaders: list[ProductFinanceBreakdownItem]  # bottom 10 by net_profit ASC
