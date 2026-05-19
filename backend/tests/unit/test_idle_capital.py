"""Unit tests for Phase 20: stoğa bağlı atıl sermaye analizi.

Tests pure logic that does NOT require a database:
  1.  _suggested_discount — 180+ days → 25 %
  2.  _suggested_discount — 90+ days  → 15 %
  3.  _suggested_discount — other slow mover → 10 %
  4.  compute_idle_capital — slow mover detected (low velocity + stale)
  5.  compute_idle_capital — fast mover NOT flagged as slow
  6.  compute_idle_capital — never-sold product gets days_since_last_sale = 9999
  7.  compute_idle_capital — freshness_ratio calculation correctness
  8.  compute_idle_capital — empty stock → all totals zero, ratio = 1.0
  9.  compute_idle_capital — slow_movers sorted by locked_cents DESC
  10. compute_idle_capital — at most 10 slow movers returned
"""

from __future__ import annotations

import datetime
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

_BACKEND_ROOT = Path(__file__).parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

from app.services.finance import _suggested_discount  # noqa: E402

# Fixed "today" used across all tests — avoids any datetime patching.
_TODAY = datetime.date(2026, 5, 15)


# ---------------------------------------------------------------------------
# 1-3: _suggested_discount threshold rules
# ---------------------------------------------------------------------------


def test_suggested_discount_180_plus_days():
    """days_of_supply >= 180 → 25 %."""
    assert _suggested_discount(180) == 25
    assert _suggested_discount(365) == 25
    assert _suggested_discount(9999) == 25


def test_suggested_discount_90_plus_days():
    """90 <= days_of_supply < 180 → 15 %."""
    assert _suggested_discount(90) == 15
    assert _suggested_discount(179) == 15
    assert _suggested_discount(120) == 15


def test_suggested_discount_other_slow_mover():
    """days_of_supply < 90 → 10 %."""
    assert _suggested_discount(31) == 10
    assert _suggested_discount(60) == 10
    assert _suggested_discount(89) == 10


# ---------------------------------------------------------------------------
# Helper: build a minimal fake Product object
# ---------------------------------------------------------------------------


def _make_product(
    pid: int,
    stock: int,
    cost_cents: int,
    name: str = "Test Ürün",
    category: str = "Test",
) -> MagicMock:
    p = MagicMock()
    p.id = pid
    p.stock_quantity = stock
    p.cost_cents = cost_cents
    p.name = name
    p.category = category
    return p


# ---------------------------------------------------------------------------
# Helper: build a mock AsyncSession for compute_idle_capital.
#
# compute_idle_capital issues exactly 2 db.execute calls:
#   [0] → products SELECT  (scalars().all() → list[Product])
#   [1] → last-sale SELECT (all() → list[(product_id, last_order_date)])
#
# _compute_velocity_map is always patched separately.
# ---------------------------------------------------------------------------


def _make_db(
    products: list,
    last_sale_rows: list,
) -> AsyncMock:
    products_scalars = MagicMock()
    products_scalars.all.return_value = products
    products_result = MagicMock()
    products_result.scalars.return_value = products_scalars

    last_sale_result = MagicMock()
    last_sale_result.all.return_value = last_sale_rows

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=[products_result, last_sale_result])
    return db


# ---------------------------------------------------------------------------
# 4. Slow mover detected
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_slow_mover_detected():
    """Product with low velocity and stale last sale is flagged as slow mover."""
    from app.services.finance import compute_idle_capital

    # 100 units in stock, velocity 0.1/day → days_of_supply = 1000 (> 30)
    # last sale was 90 days ago (> default threshold of 60)
    last_sale_dt = datetime.datetime(2026, 2, 14, 12, 0, 0, tzinfo=datetime.timezone.utc)

    product = _make_product(pid=1, stock=100, cost_cents=5000)
    db = _make_db(products=[product], last_sale_rows=[(1, last_sale_dt)])

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={1: 0.1}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.slow_sku_count == 1
    assert len(result.slow_movers) == 1
    sm = result.slow_movers[0]
    assert sm.product_id == 1
    assert sm.locked_cents == 100 * 5000
    # days_of_supply = 1000 >= 180 → discount 25 %
    assert sm.suggested_discount_pct == 25


# ---------------------------------------------------------------------------
# 5. Fast mover NOT flagged
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_fast_mover_not_slow():
    """Product with high velocity (days_of_supply <= 30) is NOT a slow mover."""
    from app.services.finance import compute_idle_capital

    # 10 units, velocity 1.0/day → days_of_supply = 10 (< 30)
    last_sale_dt = datetime.datetime(2026, 4, 1, 0, 0, 0, tzinfo=datetime.timezone.utc)

    product = _make_product(pid=2, stock=10, cost_cents=2000)
    db = _make_db(products=[product], last_sale_rows=[(2, last_sale_dt)])

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={2: 1.0}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.slow_sku_count == 0
    assert result.slow_movers == []


# ---------------------------------------------------------------------------
# 6. Never-sold product gets days_since_last_sale = 9999
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_never_sold_days_since_last_sale_is_9999():
    """Product with no order history gets days_since_last_sale = 9999."""
    from app.services.finance import compute_idle_capital

    product = _make_product(pid=3, stock=50, cost_cents=3000)
    db = _make_db(products=[product], last_sale_rows=[])  # no rows → never sold

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    # velocity = 0 → days_of_supply = inf > 30, days_since_last_sale = 9999 > 60
    assert result.slow_sku_count == 1
    sm = result.slow_movers[0]
    assert sm.days_since_last_sale == 9999
    assert sm.suggested_discount_pct == 25  # inf → caps to 25 %


# ---------------------------------------------------------------------------
# 7. freshness_ratio calculation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_freshness_ratio_calculation():
    """freshness_ratio = active_inventory / total_inventory (clamped 0-1)."""
    from app.services.finance import compute_idle_capital

    # Product A: fast mover (velocity=2.0, dos=5), cost=1000, stock=10 → locked=10_000
    # Product B: slow mover (velocity=0, no sales), cost=2000, stock=20 → locked=40_000
    # total = 50_000, slow = 40_000, active = 10_000
    # freshness_ratio = 10_000 / 50_000 = 0.2

    prod_a = _make_product(pid=10, stock=10, cost_cents=1000, name="Hızlı Ürün")
    prod_b = _make_product(pid=11, stock=20, cost_cents=2000, name="Yavaş Ürün")

    # prod_a has a very recent sale (1 day ago) → not stale
    last_sale_a = datetime.datetime(2026, 5, 14, 0, 0, 0, tzinfo=datetime.timezone.utc)
    db = _make_db(
        products=[prod_a, prod_b],
        last_sale_rows=[(10, last_sale_a)],  # prod_b has no sale row
    )

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={10: 2.0, 11: 0.0}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.total_inventory_value_cents == 50_000
    assert result.slow_movers_locked_cents == 40_000
    assert result.active_inventory_cents == 10_000
    assert abs(result.freshness_ratio - 0.2) < 1e-4


# ---------------------------------------------------------------------------
# 8. Empty stock → totals are zero
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_empty_stock_totals_zero():
    """When no products have stock > 0, all totals are 0 and ratio is 1.0."""
    from app.services.finance import compute_idle_capital

    db = _make_db(products=[], last_sale_rows=[])

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.total_inventory_value_cents == 0
    assert result.slow_movers_locked_cents == 0
    assert result.active_inventory_cents == 0
    assert result.freshness_ratio == 1.0
    assert result.slow_movers == []
    assert result.slow_sku_count == 0
    assert result.total_sku_count == 0


# ---------------------------------------------------------------------------
# 9. slow_movers sorted by locked_cents DESC
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_slow_movers_sorted_by_locked_cents_desc():
    """slow_movers list is sorted largest locked_cents first."""
    from app.services.finance import compute_idle_capital

    p1 = _make_product(pid=20, stock=5,   cost_cents=1000)   # locked =   5_000
    p2 = _make_product(pid=21, stock=100, cost_cents=3000)   # locked = 300_000
    p3 = _make_product(pid=22, stock=50,  cost_cents=2000)   # locked = 100_000

    db = _make_db(products=[p1, p2, p3], last_sale_rows=[])  # none ever sold

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.slow_sku_count == 3
    locked_values = [sm.locked_cents for sm in result.slow_movers]
    assert locked_values == sorted(locked_values, reverse=True)
    assert locked_values[0] == 300_000


# ---------------------------------------------------------------------------
# 10. At most 10 slow movers returned
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_slow_movers_capped_at_ten():
    """Even if more than 10 slow movers exist, only top 10 by locked_cents are returned."""
    from app.services.finance import compute_idle_capital

    # 15 products, none ever sold, velocity 0 → all are slow movers
    products = [
        _make_product(pid=i, stock=10 * i, cost_cents=1000)
        for i in range(1, 16)
    ]

    db = _make_db(products=products, last_sale_rows=[])

    with patch(
        "app.services.finance._compute_velocity_map",
        new=AsyncMock(return_value={}),
    ):
        result = await compute_idle_capital(db, _today=_TODAY)

    assert result.slow_sku_count == 15
    assert len(result.slow_movers) == 10
    # Verify they are the top 10 by locked_cents
    expected_top_locked = sorted(
        [10 * i * 1000 for i in range(1, 16)], reverse=True
    )[:10]
    actual_locked = [sm.locked_cents for sm in result.slow_movers]
    assert actual_locked == expected_top_locked
