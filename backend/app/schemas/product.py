import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductRead(BaseModel):
    """Read-only representation of a product SKU."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    subcategory: str | None
    scent: str | None
    burn_time_hours: int | None
    weight_grams: int | None
    price_cents: int
    cost_cents: int
    currency: str
    stock_quantity: int
    materials: list[str]
    is_vegan: bool
    is_handmade: bool
    short_description: str | None
    long_description: str | None
    seo_keywords: list[str]
    images: list[str]
    rating_avg: float | None
    rating_count: int
    created_at: datetime.date
    is_active: bool
    is_bestseller: bool
    tags: list[str]
    dimensions_diameter_cm: int | None
    dimensions_height_cm: int | None


class ProductFilterParams(BaseModel):
    """Query parameters for GET /api/v1/products."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    category: str | None = Field(default=None)
    is_active: bool | None = Field(default=None)
    is_bestseller: bool | None = Field(default=None)
