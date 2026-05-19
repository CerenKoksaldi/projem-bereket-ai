import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ListingGenerateRequest(BaseModel):
    """Attributes supplied by the user to generate a product listing via AI.

    Faz 2: Category-specific fields (scent, burn_time_hours, skin_type, etc.)
    are now folded into the `attributes` dict so the schema is sector-agnostic.
    Generic product fields (weight_grams, materials, is_vegan) remain top-level
    because they apply across every category.

    `target_audience` and `tone_of_voice` are meta-parameters for the prompt
    itself, not product properties — they stay top-level.
    """

    category: str
    attributes: dict[str, Any] = {}
    materials: list[str] = []
    weight_grams: int | None = None
    is_vegan: bool = False
    is_handmade: bool = True
    target_audience: str | None = None
    tone_of_voice: str = "Samimi & İçten"


class ProductCreateRequest(BaseModel):
    """Payload for POST /api/v1/products — create a new product SKU."""

    code: str
    name: str
    category: str
    subcategory: str | None = None
    attributes: dict[str, Any] = {}
    weight_grams: int | None = None
    price_cents: int
    cost_cents: int
    stock_quantity: int = 0
    materials: list[str] = []
    is_vegan: bool = False
    is_handmade: bool = True
    short_description: str | None = None
    long_description: str | None = None
    seo_keywords: list[str] = []
    is_bestseller: bool = False
    is_active: bool = True

    @field_validator("price_cents", "cost_cents")
    @classmethod
    def _positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("must be positive")
        return v


class ProductRead(BaseModel):
    """Read-only representation of a product SKU."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    category: str
    subcategory: str | None
    attributes: dict[str, Any]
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


class ProductFilterParams(BaseModel):
    """Query parameters for GET /api/v1/products."""

    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)
    category: str | None = Field(default=None)
    is_active: bool | None = Field(default=None)
    is_bestseller: bool | None = Field(default=None)
