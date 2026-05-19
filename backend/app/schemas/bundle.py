"""Pydantic schemas for the Bundle Engine (Phase 18)."""

from __future__ import annotations

from pydantic import BaseModel


class BundleProductSummary(BaseModel):
    id: int
    name: str
    price_cents: int
    category: str | None


class BundleRecommendation(BaseModel):
    products: list[BundleProductSummary]  # 2-3 ürün
    confidence: float  # 0-1
    source: str  # "basket" | "categorical"
    co_purchase_count: int  # basket için gerçek; categorical için 0
    avg_bundle_value_cents: int
    suggested_discount_pct: int  # 8-15


class BundleRecommendationList(BaseModel):
    items: list[BundleRecommendation]
    basket_pairs_found: int  # kaç basket pair bulundu
    categorical_pairs_used: int  # fallback kullanılan sayı
