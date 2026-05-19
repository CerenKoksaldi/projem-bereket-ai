from pydantic import BaseModel


class OrderStatusCount(BaseModel):
    status: str
    count: int
    total_cents: int


class OrderSummary(BaseModel):
    total_orders: int
    counts_by_status: list[OrderStatusCount]
    total_revenue_cents: int
