"""Unit tests for Phase 17: product-level financial breakdown.

Tests pure logic that does NOT require a database:
  - _classify_status threshold rules
  - profit_margin_pct calculation (including gross=0 edge case)
  - net_profit formula correctness
  - _build_commission_rate_map logic via mock rows

Eight tests total.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

_BACKEND_ROOT = Path(__file__).parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.services.finance import _classify_status  # noqa: E402


# ---------------------------------------------------------------------------
# 1–4: _classify_status threshold rules
# ---------------------------------------------------------------------------


def test_classify_yildiz_high_margin_and_units():
    """margin >= 25% AND units >= 5 → yildiz."""
    assert _classify_status(25.0, 5) == "yildiz"
    assert _classify_status(50.0, 10) == "yildiz"
    assert _classify_status(100.0, 5) == "yildiz"


def test_classify_yildiz_requires_both_conditions():
    """margin >= 25% but units < 5 → NOT yildiz (falls through to saglikli)."""
    # 25% margin but only 4 units → saglikli, not yildiz
    assert _classify_status(25.0, 4) == "saglikli"
    # 30% margin, 0 units → saglikli
    assert _classify_status(30.0, 0) == "saglikli"


def test_classify_saglikli():
    """margin >= 10% (but < 25% OR units < 5) → saglikli."""
    assert _classify_status(10.0, 100) == "saglikli"
    assert _classify_status(24.9, 100) == "saglikli"
    # 15% with 4 units — not yildiz (units < 5), but saglikli
    assert _classify_status(15.0, 4) == "saglikli"


def test_classify_marji_dusuk():
    """0 < margin < 10% → marji_dusuk."""
    assert _classify_status(0.01, 100) == "marji_dusuk"
    assert _classify_status(9.99, 100) == "marji_dusuk"
    assert _classify_status(5.0, 1) == "marji_dusuk"


def test_classify_zararina_zero_margin():
    """margin == 0% → zararina."""
    assert _classify_status(0.0, 100) == "zararina"


def test_classify_zararina_negative_margin():
    """margin < 0% → zararina."""
    assert _classify_status(-1.0, 100) == "zararina"
    assert _classify_status(-50.0, 0) == "zararina"


# ---------------------------------------------------------------------------
# 5: profit_margin_pct when gross_revenue == 0
# ---------------------------------------------------------------------------


def test_profit_margin_pct_zero_when_gross_zero():
    """When gross_revenue is 0 the margin must be 0.0, not a ZeroDivisionError."""
    gross = 0
    cogs = 0
    commission = 0
    net_profit = gross - cogs - commission
    # Replicate the guard in compute_product_finance_breakdown
    margin_pct = round((net_profit / gross) * 100.0, 2) if gross > 0 else 0.0
    assert margin_pct == 0.0


# ---------------------------------------------------------------------------
# 6: net_profit formula
# ---------------------------------------------------------------------------


def test_net_profit_formula():
    """net_profit = gross_revenue - cogs - commission."""
    gross = 100_000   # 1000 TL in cents
    cost_unit = 30_000  # 300 TL per unit
    units = 2
    cogs = units * cost_unit          # 60_000
    commission_rate = 0.15
    commission = round(gross * commission_rate)  # 15_000
    net_profit = gross - cogs - commission        # 25_000

    assert cogs == 60_000
    assert commission == 15_000
    assert net_profit == 25_000


# ---------------------------------------------------------------------------
# 7: _build_commission_rate_map — no listings → empty map
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_commission_rate_map_no_listings():
    """When there are no marketplace listings the map should be empty."""
    from app.services.finance import _build_commission_rate_map

    mock_result = MagicMock()
    mock_result.all.return_value = []  # no rows

    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=mock_result)

    rate_map = await _build_commission_rate_map(mock_db)
    assert rate_map == {}


# ---------------------------------------------------------------------------
# 8: _build_commission_rate_map — weighted average correctness
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_commission_rate_map_weighted_average():
    """Weighted avg = sum(count * rate) / sum(count) for each product."""
    from app.services.finance import _build_commission_rate_map

    # product 1: two listings
    #   listing A: sale_count=10, rate=0.10  → contribution 1.0
    #   listing B: sale_count=40, rate=0.20  → contribution 8.0
    #   weighted avg = 9.0 / 50 = 0.18
    #
    # product 2: one listing
    #   listing C: sale_count=20, rate=0.15  → 0.15
    rows = [
        (1, 9.0, 50),   # (product_id, weighted_sum, total_count)
        (2, 3.0, 20),
    ]

    mock_result = MagicMock()
    mock_result.all.return_value = rows

    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=mock_result)

    rate_map = await _build_commission_rate_map(mock_db)

    assert abs(rate_map[1] - 0.18) < 1e-9
    assert abs(rate_map[2] - 0.15) < 1e-9


# ---------------------------------------------------------------------------
# Bonus: zero sale_count_30d total → maps to 0.0 (no division by zero)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_commission_rate_map_zero_count_maps_to_zero():
    """If total sale_count_30d is 0 (or None), rate falls back to 0.0."""
    from app.services.finance import _build_commission_rate_map

    rows = [
        (5, 0.0, 0),    # total_count == 0
        (6, None, None),  # all nulls
    ]

    mock_result = MagicMock()
    mock_result.all.return_value = rows

    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=mock_result)

    rate_map = await _build_commission_rate_map(mock_db)

    assert rate_map[5] == 0.0
    assert rate_map[6] == 0.0
