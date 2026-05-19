"""Schemas for Phase 22 — Velocity-Based Dynamic Pricing."""

from __future__ import annotations

from pydantic import BaseModel


class PricingRecommendation(BaseModel):
    product_id: int
    product_name: str
    current_price_cents: int
    suggested_price_cents: int
    change_pct: float  # +7.0, -12.5 gibi
    action: str  # "increase" | "decrease" | "hold"
    velocity_30d: float  # günlük ortalama satış
    stock_quantity: int
    expected_monthly_revenue_delta_cents: int  # + veya -
    confidence: float  # 0-1
    rationale: str  # Türkçe kısa açıklama


class PricingRecommendationList(BaseModel):
    increases: list[PricingRecommendation]  # fiyat artış önerileri
    decreases: list[PricingRecommendation]  # indirim önerileri
    total_expected_gain_cents: int  # increases delta toplamı
    total_expected_savings_cents: int  # decreases delta (negatif olabilir)
