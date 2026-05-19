"""Pydantic schemas for the Pazaryeri Komutanı (Marketplace Command Center)."""

from __future__ import annotations

import datetime

from pydantic import BaseModel, field_validator


class MarketplaceAccountRead(BaseModel):
    """Summary of a marketplace seller account with listing count."""

    id: int
    name: str
    code: str
    commission_rate: float
    color_hex: str
    logo_url: str | None
    is_connected: bool
    last_sync_at: datetime.datetime
    listing_count: int

    model_config = {"from_attributes": True}


class MarketplaceListingRead(BaseModel):
    """Full marketplace listing with marketplace name attached."""

    id: int
    marketplace_id: int
    marketplace_name: str
    marketplace_code: str
    product_id: int
    external_listing_id: str
    listing_price_cents: int
    listing_stock: int
    status: str
    sale_count_30d: int
    view_count_30d: int
    last_updated_at: datetime.datetime

    model_config = {"from_attributes": True}


class MarketplacePlatformSummary(BaseModel):
    """Aggregated totals and product highlights per marketplace platform."""

    marketplace_id: int
    name: str
    code: str
    color_hex: str
    commission_rate: float
    list_count: int
    active_count: int
    total_revenue_cents: int
    avg_price_cents: int
    top_products: list[dict]
    weak_products: list[dict]


class MarketplaceOverview(BaseModel):
    """Cross-platform aggregated view for all connected marketplaces."""

    platforms: list[MarketplacePlatformSummary]
    total_revenue_cents: int
    total_listings: int


class MarketplaceProductComparison(BaseModel):
    """A single product compared across all marketplace platforms."""

    product: dict
    listings_by_platform: list[MarketplaceListingRead]
    best_platform_code: str
    worst_platform_code: str


class ListingUpdateRequest(BaseModel):
    """Partial update request for a marketplace listing."""

    listing_price_cents: int | None = None
    listing_stock: int | None = None
    status: str | None = None

    @field_validator("listing_price_cents")
    @classmethod
    def price_must_be_positive(cls, v: int | None) -> int | None:
        if v is not None and v <= 0:
            raise ValueError("listing_price_cents must be greater than 0")
        return v

    @field_validator("listing_stock")
    @classmethod
    def stock_must_be_non_negative(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("listing_stock must be >= 0")
        return v

    @field_validator("status")
    @classmethod
    def status_must_be_valid(cls, v: str | None) -> str | None:
        if v is not None and v not in {"active", "out_of_stock", "paused"}:
            raise ValueError("status must be one of: active, out_of_stock, paused")
        return v


class ListingUpdateResponse(BaseModel):
    """Response after updating a marketplace listing."""

    listing: MarketplaceListingRead
