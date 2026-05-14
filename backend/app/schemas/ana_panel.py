"""Pydantic schemas for the Ana Panel (dashboard KPIs) feature.

These models are the request/response boundary for
``GET /api/v1/dashboard/kpis`` and ``GET /api/v1/dashboard/summary``.

Money is kept as integer cents throughout the service layer.
Float conversion for display (TL) happens only in the AI prompt helper.
"""

from __future__ import annotations

from pydantic import BaseModel


class BereketSkoru(BaseModel):
    """Weighted sub-scores that make up the overall Bereket health score."""

    finans: float
    operasyon: float
    musteri: float
    buyume: float
    genel: float


class DashboardKPIs(BaseModel):
    """Full KPI payload for the Ana Panel dashboard tile set."""

    period: str  # "7d", "30d", or "all"
    total_revenue_cents: int
    order_count: int
    avg_basket_cents: int
    return_rate: float  # percentage 0-100
    critical_stock_count: int
    nakit_omru_gun: int
    bereket: BereketSkoru
