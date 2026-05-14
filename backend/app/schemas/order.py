import datetime

from pydantic import BaseModel, ConfigDict, Field


class OrderItemRead(BaseModel):
    """Read-only representation of a single line item within an order."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    product_code: str | None = Field(
        default=None,
        description="Denormalized from the related Product for UI convenience.",
    )
    product_name_snapshot: str
    quantity: int
    unit_price_cents: int
    discount_cents: int
    subtotal_cents: int
    currency: str


class OrderRead(BaseModel):
    """Read-only representation of a customer order including its line items."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str
    customer_id: str
    customer_email: str
    order_date: datetime.datetime
    status: str
    subtotal_cents: int
    shipping_fee_cents: int
    discount_code: str | None
    discount_amount_cents: int
    total_cents: int
    currency: str
    payment_method: str | None
    cargo_company: str | None
    tracking_number: str | None
    delivered_at: datetime.datetime | None
    shipping_city: str | None
    shipping_district: str | None
    items: list[OrderItemRead]


class OrderFilterParams(BaseModel):
    """Query parameters for GET /api/v1/orders."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    status: str | None = Field(default=None)
    customer_id: str | None = Field(default=None)
    from_date: datetime.date | None = Field(default=None)
    to_date: datetime.date | None = Field(default=None)
