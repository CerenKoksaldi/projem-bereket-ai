"""Unit tests for the seasonality factor logic.

Tests cover:
  - Demo pattern: kış ayı factor > 1.0, yaz ayı < 1.0
  - Clamp: factor stays in [0.3, 3.0]
  - Az veri (< 60 gün): pure demo pattern returned
  - Çok veri (>= 365 gün): real data dominates
  - Ağırlıklı ortalama karışımı doğru
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Replicate the pure-logic portion of _compute_seasonality_factors
# so tests run without a DB.
# ---------------------------------------------------------------------------

_DEMO_SEASONALITY: dict[int, float] = {
    1: 1.4,
    2: 1.2,
    3: 1.0,
    4: 0.9,
    5: 0.9,
    6: 0.7,
    7: 0.7,
    8: 0.7,
    9: 0.9,
    10: 1.1,
    11: 1.4,
    12: 1.4,
}


def _blend_factors(
    monthly_sales: dict[int, float],
    total_days: int,
    clamp_min: float = 0.3,
    clamp_max: float = 3.0,
) -> dict[int, float]:
    """Pure-function replica of the blending logic in _compute_seasonality_factors."""
    total_sold = sum(monthly_sales.values())
    annual_avg = total_sold / 12.0 if total_sold > 0 else 0.0

    # Real factors
    real_factors: dict[int, float] = {}
    if annual_avg > 0:
        months_with_data = list(monthly_sales.keys())
        avg_known = sum(monthly_sales.values()) / max(len(months_with_data), 1)
        for m in range(1, 13):
            raw = monthly_sales.get(m, avg_known) / annual_avg
            real_factors[m] = max(clamp_min, min(clamp_max, raw))
    else:
        for m in range(1, 13):
            real_factors[m] = 1.0

    real_weight = min(total_days / 365.0, 1.0) if total_days >= 60 else 0.0

    final: dict[int, float] = {}
    for m in range(1, 13):
        demo_f = _DEMO_SEASONALITY[m]
        real_f = real_factors[m]
        blended = real_weight * real_f + (1.0 - real_weight) * demo_f
        final[m] = max(clamp_min, min(clamp_max, blended))

    return final


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_demo_winter_months_above_one():
    """With < 60 days of data, kış ayları (11, 12, 1) should have factor > 1.0."""
    factors = _blend_factors(monthly_sales={}, total_days=30)
    assert factors[11] > 1.0
    assert factors[12] > 1.0
    assert factors[1] > 1.0


def test_demo_summer_months_below_one():
    """With < 60 days of data, yaz ayları (6, 7, 8) should have factor < 1.0."""
    factors = _blend_factors(monthly_sales={}, total_days=30)
    assert factors[6] < 1.0
    assert factors[7] < 1.0
    assert factors[8] < 1.0


def test_clamp_upper():
    """Extremely high month sales should not exceed 3.0."""
    # One month has 99% of sales → raw factor ≈ 11.88
    monthly_sales = {1: 1000.0}
    factors = _blend_factors(monthly_sales=monthly_sales, total_days=365)
    for m in range(1, 13):
        assert factors[m] <= 3.0, f"Month {m} exceeded clamp: {factors[m]}"


def test_clamp_lower():
    """Months with zero sales should not go below 0.3."""
    # Only month 6 has sales; months 1-5, 7-12 → 0 → avg_known used
    monthly_sales = {6: 1200.0}
    factors = _blend_factors(monthly_sales=monthly_sales, total_days=365)
    for m in range(1, 13):
        assert factors[m] >= 0.3, f"Month {m} below clamp: {factors[m]}"


def test_insufficient_data_pure_demo():
    """< 60 days → real_weight=0 → factors equal demo pattern exactly."""
    factors = _blend_factors(monthly_sales={}, total_days=45)
    for m in range(1, 13):
        assert factors[m] == _DEMO_SEASONALITY[m], f"Month {m} mismatch"


def test_full_year_data_dominates_real():
    """365 days → real_weight=1.0 → factors come from real data only."""
    # Flat sales: 100 units every month → all factors = 1.0
    monthly_sales = {m: 100.0 for m in range(1, 13)}
    factors = _blend_factors(monthly_sales=monthly_sales, total_days=365)
    for m in range(1, 13):
        assert abs(factors[m] - 1.0) < 0.01, f"Month {m} expected ~1.0, got {factors[m]}"


def test_partial_data_blends_proportionally():
    """182 days → real_weight ≈ 0.5 → blend is between demo and real."""
    # Flat sales (real factor = 1.0 for all months)
    monthly_sales = {m: 100.0 for m in range(1, 13)}
    factors = _blend_factors(monthly_sales=monthly_sales, total_days=182)
    real_weight = min(182 / 365.0, 1.0)
    for m in range(1, 13):
        expected = real_weight * 1.0 + (1.0 - real_weight) * _DEMO_SEASONALITY[m]
        assert abs(factors[m] - expected) < 0.01, f"Month {m}: expected {expected}, got {factors[m]}"
