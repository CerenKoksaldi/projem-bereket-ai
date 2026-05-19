"""Unit tests for safety stock formula and threshold logic.

Tests cover:
  - Z=1.645, SS = Z * std * sqrt(lead_time)
  - Status thresholds: ACIL, yakinda_siparis, yeterli
  - std=0 edge case
  - days_of_supply calculation
  - reorder_point formula
"""

from __future__ import annotations

import math

import pytest

# Safety stock constants (mirrors service implementation)
_Z_95 = 1.645
_LEAD_TIME = 7
_SERVICE_LEVEL = 0.95


# ---------------------------------------------------------------------------
# Pure formula helpers (extracted from service for unit testing)
# ---------------------------------------------------------------------------


def _compute_safety_stock(std_daily: float, lead_time: int = _LEAD_TIME) -> int:
    """SS = Z(0.95) * std_daily * sqrt(lead_time), rounded to int."""
    return max(0, round(_Z_95 * std_daily * math.sqrt(lead_time)))


def _compute_reorder_point(avg_daily: float, safety_stock: int, lead_time: int = _LEAD_TIME) -> int:
    """reorder_point = round(avg_daily * lead_time) + safety_stock."""
    return round(avg_daily * lead_time) + safety_stock


def _compute_status(current_stock: int, reorder_point: int) -> str:
    if current_stock <= reorder_point:
        return "ACIL"
    elif current_stock <= reorder_point * 1.5:
        return "yakinda_siparis"
    else:
        return "yeterli"


def _compute_days_of_supply(current_stock: int, avg_daily: float) -> float:
    if avg_daily > 0:
        return current_stock / avg_daily
    return float("inf")


# ---------------------------------------------------------------------------
# Tests — safety stock formula
# ---------------------------------------------------------------------------


def test_safety_stock_formula_exact():
    """SS = Z(0.95) * std * sqrt(lead_time_days). Z=1.645, lead=7."""
    std = 3.0
    expected = 1.645 * 3.0 * math.sqrt(7)
    assert _compute_safety_stock(std) == round(expected)


def test_safety_stock_zero_std():
    """When std=0, safety stock must be 0."""
    assert _compute_safety_stock(0.0) == 0


def test_safety_stock_always_non_negative():
    """Safety stock is never negative."""
    assert _compute_safety_stock(0.0) >= 0
    assert _compute_safety_stock(0.5) >= 0


def test_safety_stock_scales_with_lead_time():
    """Longer lead time → higher safety stock (all else equal)."""
    std = 2.0
    ss_7 = _compute_safety_stock(std, lead_time=7)
    ss_14 = _compute_safety_stock(std, lead_time=14)
    assert ss_14 > ss_7


# ---------------------------------------------------------------------------
# Tests — reorder point
# ---------------------------------------------------------------------------


def test_reorder_point_std_zero():
    """When std=0, SS=0, reorder_point = avg * lead_time."""
    avg = 5.0
    ss = _compute_safety_stock(0.0)
    rp = _compute_reorder_point(avg, ss)
    assert rp == round(avg * _LEAD_TIME)


def test_reorder_point_with_nonzero_std():
    """reorder_point must exceed avg*lead when SS > 0."""
    avg = 4.0
    std = 2.0
    ss = _compute_safety_stock(std)
    rp = _compute_reorder_point(avg, ss)
    assert rp > round(avg * _LEAD_TIME)
    assert rp == round(avg * _LEAD_TIME) + ss


# ---------------------------------------------------------------------------
# Tests — status thresholds
# ---------------------------------------------------------------------------


def test_status_acil_at_reorder_point():
    """current_stock == reorder_point → ACIL."""
    rp = 50
    assert _compute_status(current_stock=50, reorder_point=rp) == "ACIL"


def test_status_acil_below_reorder_point():
    """current_stock < reorder_point → ACIL."""
    rp = 50
    assert _compute_status(current_stock=30, reorder_point=rp) == "ACIL"


def test_status_yakinda_siparis():
    """reorder_point < stock <= reorder_point * 1.5 → yakinda_siparis."""
    rp = 50
    # 50 < 70 <= 75
    assert _compute_status(current_stock=70, reorder_point=rp) == "yakinda_siparis"


def test_status_yeterli():
    """stock > reorder_point * 1.5 → yeterli."""
    rp = 50
    # 100 > 75
    assert _compute_status(current_stock=100, reorder_point=rp) == "yeterli"


# ---------------------------------------------------------------------------
# Tests — days of supply
# ---------------------------------------------------------------------------


def test_days_of_supply_normal():
    """days_of_supply = current_stock / avg_daily."""
    assert _compute_days_of_supply(100, 5.0) == pytest.approx(20.0)


def test_days_of_supply_zero_velocity():
    """If avg_daily==0, days_of_supply is inf (no depletion)."""
    result = _compute_days_of_supply(50, 0.0)
    assert result == float("inf")
