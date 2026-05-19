import datetime

from pydantic import BaseModel, ConfigDict, Field


class ReviewRead(BaseModel):
    """Read-only representation of a product review."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str
    product_id: int
    product_code: str | None = Field(
        default=None,
        description="Denormalized product code for UI convenience.",
    )
    customer_id: str
    customer_name: str
    rating: int
    title: str | None
    body: str
    sentiment: str
    verified_purchase: bool
    helpful_votes: int
    date: datetime.date
    reply_from_seller: str | None
    complaint_category: str | None = None


class ReviewFilterParams(BaseModel):
    """Query parameters for GET /api/v1/reviews."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    product_id: int | None = Field(default=None)
    sentiment: str | None = Field(default=None)
    rating: int | None = Field(default=None, description="Exact rating match (1–5).")
    min_rating: int | None = Field(default=None)
