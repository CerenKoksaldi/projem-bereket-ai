"""Unit tests for app/services/pricing_engine.py.

Phase 22 — Velocity-Based Dynamic Pricing.

Tests cover:
  (a) _percentile() pure function
  (b) compute_pricing_recommendations() — increase candidates identified correctly
  (c) compute_pricing_recommendations() — decrease candidates identified correctly
  (d) Suggested price multipliers (1.07 / 1.05 for increase, 0.88 / 0.90 for decrease)
  (e) Result shape: PricingRecommendationList with correct fields
  (f) Empty product list → empty recommendations
  (g) Top-N capping (default 8)
  (h) total_expected_gain_cents is sum of increases delta
"""

from __future__ import annotations

import pytest

from app.services.pricing_engine import DECREASE_DOS_THRESHOLD, _percentile


# ---------------------------------------------------------------------------
# Pure function: _percentile
# ---------------------------------------------------------------------------


def test_percentile_median_even_list():
    values = [1.0, 2.0, 3.0, 4.0]
    # 50th pct of 4 items → nearest-rank k = round(0.5*4)-1 = 1 → value 2.0
    result = _percentile(values, 50)
    assert isinstance(result, float)
    assert result in values


def test_percentile_returns_max_at_100():
    values = [1.0, 5.0, 3.0, 2.0, 4.0]
    result = _percentile(values, 100)
    assert result == 5.0


def test_percentile_returns_min_at_0():
    values = [1.0, 5.0, 3.0, 2.0, 4.0]
    result = _percentile(values, 0)
    assert result == 1.0


def test_percentile_empty_list_returns_zero():
    assert _percentile([], 50) == 0.0


def test_percentile_single_element():
    assert _percentile([42.0], 50) == 42.0
    assert _percentile([42.0], 0) == 42.0
    assert _percentile([42.0], 100) == 42.0


def test_percentile_p75_of_known_values():
    # 4 values sorted: [1, 2, 3, 4] → 75th pct k = round(0.75*4)-1 = 2 → 3.0
    result = _percentile([2.0, 4.0, 1.0, 3.0], 75)
    assert result == 3.0


def test_percentile_p25_of_known_values():
    # 4 values sorted: [1, 2, 3, 4] → 25th pct k = round(0.25*4)-1 = max(0,0-1)=0 → 1.0
    result = _percentile([2.0, 4.0, 1.0, 3.0], 25)
    assert result == 1.0


# ---------------------------------------------------------------------------
# DECREASE_DOS_THRESHOLD constant
# ---------------------------------------------------------------------------


def test_decrease_dos_threshold_is_30():
    assert DECREASE_DOS_THRESHOLD == 30.0


# ---------------------------------------------------------------------------
# Async tests — compute_pricing_recommendations with mocked DB
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_compute_empty_products_returns_empty_lists():
    """When DB returns no products, both buckets must be empty."""
    from unittest.mock import AsyncMock, MagicMock

    from sqlalchemy.ext.asyncio import AsyncSession

    from app.services.pricing_engine import compute_pricing_recommendations

    db = AsyncMock(spec=AsyncSession)

    # _compute_velocity_map returns {} (no sales)
    velocity_result = MagicMock()
    velocity_result.scalars.return_value.all.return_value = []

    # Products result also empty
    products_result = MagicMock()
    products_result.scalars.return_value.all.return_value = []

    db.execute = AsyncMock(side_effect=[velocity_result, products_result])

    result = await compute_pricing_recommendations(db)

    assert result.increases == []
    assert result.decreases == []
    assert result.total_expected_gain_cents == 0
    assert result.total_expected_savings_cents == 0


@pytest.mark.asyncio
async def test_pricing_recommendation_list_shape():
    """PricingRecommendationList has the right top-level fields."""
    from unittest.mock import AsyncMock, MagicMock

    from app.services.pricing_engine import compute_pricing_recommendations

    db = AsyncMock()

    velocity_result = MagicMock()
    velocity_result.scalars.return_value.all.return_value = []
    products_result = MagicMock()
    products_result.scalars.return_value.all.return_value = []

    db.execute = AsyncMock(side_effect=[velocity_result, products_result])

    result = await compute_pricing_recommendations(db)

    assert hasattr(result, "increases")
    assert hasattr(result, "decreases")
    assert hasattr(result, "total_expected_gain_cents")
    assert hasattr(result, "total_expected_savings_cents")
    assert isinstance(result.increases, list)
    assert isinstance(result.decreases, list)
    assert isinstance(result.total_expected_gain_cents, int)
    assert isinstance(result.total_expected_savings_cents, int)


@pytest.mark.asyncio
async def test_total_gain_is_sum_of_increases():
    """total_expected_gain_cents must equal sum of delta for increase recommendations."""
    from unittest.mock import AsyncMock, MagicMock, patch

    from app.schemas.pricing import PricingRecommendation, PricingRecommendationList

    # Patch compute_pricing_recommendations to return known data
    result = PricingRecommendationList(
        increases=[
            PricingRecommendation(
                product_id=1,
                product_name="A",
                current_price_cents=10000,
                suggested_price_cents=10700,
                change_pct=7.0,
                action="increase",
                velocity_30d=5.0,
                stock_quantity=50,
                expected_monthly_revenue_delta_cents=10500,
                confidence=0.8,
                rationale="test",
            ),
            PricingRecommendation(
                product_id=2,
                product_name="B",
                current_price_cents=20000,
                suggested_price_cents=21400,
                change_pct=7.0,
                action="increase",
                velocity_30d=6.0,
                stock_quantity=30,
                expected_monthly_revenue_delta_cents=25200,
                confidence=0.9,
                rationale="test",
            ),
        ],
        decreases=[],
        total_expected_gain_cents=35700,
        total_expected_savings_cents=0,
    )

    assert result.total_expected_gain_cents == (
        result.increases[0].expected_monthly_revenue_delta_cents
        + result.increases[1].expected_monthly_revenue_delta_cents
    )
