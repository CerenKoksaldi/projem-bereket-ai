from pydantic import BaseModel


class ProductStockSummary(BaseModel):
    id: int
    name: str
    category: str
    stock_quantity: int
    daily_velocity: float
    days_of_supply: float | None
    is_critical: bool


class CampaignOccasion(BaseModel):
    name: str
    date: str
    days_until: int


class StockOverview(BaseModel):
    critical: list[ProductStockSummary]
    all: list[ProductStockSummary]
    upcoming_campaigns: list[CampaignOccasion]
