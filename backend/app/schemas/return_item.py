import datetime

from pydantic import BaseModel, ConfigDict, Field


class ReturnRead(BaseModel):
    """Read-only representation of a customer return event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str
    order_id: int
    order_external_id: str | None = Field(
        default=None,
        description="Denormalized external_id of the parent order for UI convenience.",
    )
    product_id: int
    product_code: str | None = Field(
        default=None,
        description="Denormalized product code for UI convenience.",
    )
    customer_id: str
    return_date: datetime.date
    reason_code: str
    reason_detail: str | None
    quantity_returned: int
    refund_amount_cents: int
    currency: str
    refund_method: str | None
    refund_status: str
    customer_sentiment: str
    resolved_at: datetime.date | None


class ReturnFilterParams(BaseModel):
    """Query parameters for GET /api/v1/returns."""

    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)
    reason_code: str | None = Field(default=None)
    refund_status: str | None = Field(default=None)
    customer_sentiment: str | None = Field(default=None)
