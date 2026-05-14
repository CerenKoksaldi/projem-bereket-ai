import datetime

from pydantic import BaseModel, ConfigDict, Field


class CompetitorProductRead(BaseModel):
    """Read-only representation of an observed competitor listing."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_site: str
    product_name: str
    price_cents: int
    currency: str
    description: str | None
    scent: str | None
    materials: list[str]
    rating_avg: float | None
    rating_count: int
    stock_quantity: int | None
    category: str
    observed_at: datetime.datetime


class CompetitorFilterParams(BaseModel):
    """Query parameters for GET /api/v1/competitors."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    source_site: str | None = Field(default=None)
    category: str | None = Field(default=None)
    scent: str | None = Field(default=None)
