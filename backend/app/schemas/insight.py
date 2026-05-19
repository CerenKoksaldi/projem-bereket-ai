"""Pydantic schemas for the Bereket Insight Engine.

The InsightSignals model is a flat snapshot of the three cross-module
signals — cash flow, stock, competitor — that feed the prompt.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class InsightSignals(BaseModel):
    """Cross-module signal bundle for the Insight Engine prompt."""

    # Cash flow
    cashflow_danger_date: str | None = Field(
        None, description="ISO date of first cash-danger day within horizon (or None)."
    )
    cashflow_days_until_danger: int | None = Field(
        None, description="Days from today until first cash-danger day (or None)."
    )

    # Stockout
    top_stockout_product: str | None = None
    top_stockout_severity: str | None = Field(
        None, description="'yüksek' | 'orta' | 'düşük'"
    )
    top_stockout_days: float | None = Field(
        None, description="Days remaining until stockout."
    )

    # Idle capital
    top_idle_product: str | None = None
    top_idle_locked_tl: float | None = Field(
        None, description="TL value locked in the top slow-moving product."
    )

    # Competitor
    competitor_product_name: str | None = None
    competitor_price_gap_pct: float | None = Field(
        None,
        description="Positive = we are more expensive, negative = we are cheaper.",
    )
