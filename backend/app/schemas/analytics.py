from pydantic import BaseModel


class DailySale(BaseModel):
    date: str  # ISO date "YYYY-MM-DD"
    total_cents: int
    order_count: int


class CategorySale(BaseModel):
    category: str
    total_cents: int
    order_count: int


class TopProduct(BaseModel):
    name: str
    total_quantity: int
    total_cents: int


class RatingPoint(BaseModel):
    rating: int  # 1–5
    count: int


class AnalyticsData(BaseModel):
    daily_sales: list[DailySale]
    sales_by_category: list[CategorySale]
    top_products: list[TopProduct]
    rating_distribution: list[RatingPoint]
