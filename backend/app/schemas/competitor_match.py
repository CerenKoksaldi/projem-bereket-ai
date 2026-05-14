"""Pydantic schemas for the Rakip Radarı matching API."""

from pydantic import BaseModel, ConfigDict


class OurProductSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str
    scent: str | None
    materials: list[str]
    price_cents: int
    rating_avg: float | None


class CompetitorMatch(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_site: str
    product_name: str
    price_cents: int
    scent: str | None
    materials: list[str]
    rating_avg: float | None
    price_diff_cents: int  # positive = competitor cheaper, negative = competitor more expensive


class CompetitorMatchResult(BaseModel):
    our_product: OurProductSummary
    competitors: list[CompetitorMatch]  # up to 3
