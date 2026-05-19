from pydantic import BaseModel, Field


class StockAdjustRequest(BaseModel):
    """Request body for PATCH /api/v1/products/{product_id}/stock."""

    delta: int = Field(
        ...,
        description="Positive to add stock, negative to remove. Cannot make stock go below 0.",
    )


class StockAdjustResponse(BaseModel):
    """Response for stock adjustment."""

    product_id: int
    new_stock_quantity: int
