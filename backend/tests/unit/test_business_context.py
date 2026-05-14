"""Unit tests for services/business_context.py.

Uses a lightweight stub session (MagicMock) that returns fixed scalar results
so no real DB is required.  Tests:
  (a) deterministic output for a fixed DB state contains expected substrings
  (b) cache hit on same key — _assemble_text is NOT called a second time
  (c) cache miss when max_order_id changes
  (d) money formatted as Turkish 1.234,56 TL convention
  (e) cache_key changes when date_utc changes
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.business_context import (
    BusinessContext,
    _format_tl,
    build_business_context,
    clear_cache,
)


# ---------------------------------------------------------------------------
# Money formatting
# ---------------------------------------------------------------------------


def test_format_tl_basic():
    assert _format_tl(25986) == "259,86"


def test_format_tl_thousands():
    # 1_234_567 cents = 12_345.67 TL → "12.345,67"
    assert _format_tl(1_234_567) == "12.345,67"


def test_format_tl_zero():
    assert _format_tl(0) == "0,00"


def test_format_tl_round_number():
    # 100_00 cents = 100.00 TL → "100,00"
    assert _format_tl(10_000) == "100,00"


# ---------------------------------------------------------------------------
# Stub session factory
# ---------------------------------------------------------------------------


def _make_scalar_result(value):
    """Return a mock that behaves like ``await db.execute(...).scalar_one()``."""
    result = MagicMock()
    result.scalar_one.return_value = value
    result.scalar_one_or_none.return_value = value
    return result


def _make_one_result(values):
    """Return a mock that behaves like ``await db.execute(...).one()``."""
    # Use a real tuple so indexing and formatting work without MagicMock surprises.
    result = MagicMock()
    result.one.return_value = tuple(values)
    return result


def _make_all_result(rows):
    result = MagicMock()
    result.all.return_value = rows
    return result


def _make_first_result(row):
    result = MagicMock()
    result.first.return_value = row
    return result


def _make_scalars_result(items):
    result = MagicMock()
    scalars_mock = MagicMock()
    scalars_mock.all.return_value = items
    result.scalars.return_value = scalars_mock
    return result


# ---------------------------------------------------------------------------
# Fake product rows
# ---------------------------------------------------------------------------


def _make_product(
    code: str,
    name: str,
    price_cents: int,
    stock: int,
    is_bestseller: bool = False,
) -> MagicMock:
    p = MagicMock()
    p.code = code
    p.name = name
    p.price_cents = price_cents
    p.stock_quantity = stock
    p.is_bestseller = is_bestseller
    return p


# ---------------------------------------------------------------------------
# Build a stub AsyncSession
# ---------------------------------------------------------------------------


def _build_stub_session(
    max_order_id: int | None = 500,
    max_review_id: int | None = 168,
    max_return_id: int | None = 25,
    products_count: int = 30,
    active_count: int = 28,
    low_stock_count: int = 3,
    recent_orders_count: int = 42,
    recent_revenue_cents: int = 1_250_000,
    top_sku_code: str = "MUM-007",
    top_sku_name: str = "Lavanta Mum",
    top_sku_qty: int = 18,
    total_reviews: int = 168,
    avg_rating: float = 4.2,
    sent_rows=None,
    total_returns: int = 25,
    top_reason_code: str = "hasar",
    top_reason_cnt: int = 10,
    top_products=None,
) -> AsyncMock:
    if sent_rows is None:
        pozitif_row = MagicMock()
        pozitif_row.sentiment = "pozitif"
        pozitif_row.cnt = 120
        negatif_row = MagicMock()
        negatif_row.sentiment = "negatif"
        negatif_row.cnt = 30
        notr_row = MagicMock()
        notr_row.sentiment = "nötr"
        notr_row.cnt = 18
        sent_rows = [pozitif_row, negatif_row, notr_row]

    if top_products is None:
        top_products = [
            _make_product("MUM-001", "Vanilya Mum", 25986, 120, False),
            _make_product("MUM-007", "Lavanta Mum", 18900, 98, True),
            _make_product("MUM-003", "Gül Mum", 22500, 75, False),
            _make_product("ARO-001", "Aromaterapi Yağı", 34500, 60, False),
            _make_product("MUM-005", "Nane Mum", 19900, 50, False),
        ]

    top_reason_row = MagicMock()
    top_reason_row.reason_code = top_reason_code
    top_reason_row.cnt = top_reason_cnt

    # each call to db.execute() returns the next item in sequence
    execute_returns = [
        # _compute_cache_key: 4 calls
        _make_scalar_result(max_order_id),    # max(Order.id)
        _make_scalar_result(max_review_id),   # max(Review.id)
        _make_scalar_result(max_return_id),   # max(ReturnItem.id)
        _make_scalar_result(products_count),  # count(products)
        # _assemble_text: product portfolio
        _make_scalars_result(top_products),   # top 5 products
        _make_scalar_result(active_count),    # active count
        _make_scalar_result(low_stock_count), # low stock count
        # recent orders — always a .one() result
        _make_one_result([recent_orders_count, recent_revenue_cents]),
    ]

    # top-SKU query only issued when recent_orders_count > 0
    if recent_orders_count > 0:
        top_sku_row = MagicMock()
        top_sku_row.code = top_sku_code
        top_sku_row.name = top_sku_name
        top_sku_row.qty = top_sku_qty
        execute_returns.append(_make_first_result(top_sku_row))

    execute_returns += [
        # reviews — values must be plain Python types so f-string formatting works
        _make_one_result([total_reviews, avg_rating]),
        _make_all_result(sent_rows),          # sentiment distribution
        # returns
        _make_scalar_result(total_returns),
        _make_first_result(top_reason_row),
    ]

    db = AsyncMock()
    db.execute = AsyncMock(side_effect=execute_returns)
    return db


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_build_business_context_contains_product_names():
    """Output text must mention top-product names from the seeded set."""
    clear_cache()
    db = _build_stub_session()

    ctx = await build_business_context(db)

    assert isinstance(ctx, BusinessContext)
    assert "MUM-001" in ctx.text
    assert "Vanilya Mum" in ctx.text
    assert "MUM-007" in ctx.text
    assert "Lavanta Mum" in ctx.text


@pytest.mark.asyncio
async def test_build_business_context_contains_revenue():
    """Output text must include a Turkish-formatted TL amount for revenue."""
    clear_cache()
    db = _build_stub_session(recent_revenue_cents=1_250_000)

    ctx = await build_business_context(db)

    # 1_250_000 cents = 12_500.00 TL → Turkish: "12.500,00"
    assert "12.500,00" in ctx.text


@pytest.mark.asyncio
async def test_build_business_context_contains_review_summary():
    """Output text must include review count and avg rating."""
    clear_cache()
    db = _build_stub_session(total_reviews=168, avg_rating=4.2)

    ctx = await build_business_context(db)

    assert "168" in ctx.text
    assert "4.2" in ctx.text


@pytest.mark.asyncio
async def test_build_business_context_cache_hit():
    """Second call with same DB state returns cached result; _assemble_text is not re-run.

    The key-computation queries (4 cheap max/count lookups) ARE still executed on
    the second call — that's how we know the key matches the cached entry.
    Only the heavy _assemble_text queries (9+ calls) are skipped.
    """
    clear_cache()
    db = _build_stub_session()

    ctx1 = await build_business_context(db)

    # Provide only the 4 key-lookup returns for the second call.
    # If _assemble_text were re-run it would exhaust these 4 quickly and raise StopIteration.
    key_only_returns = [
        _make_scalar_result(500),  # max(Order.id)
        _make_scalar_result(168),  # max(Review.id)
        _make_scalar_result(25),   # max(ReturnItem.id)
        _make_scalar_result(30),   # count(products)
    ]
    db.execute = AsyncMock(side_effect=key_only_returns)

    ctx2 = await build_business_context(db)

    assert ctx1.cache_key == ctx2.cache_key
    assert ctx1.text == ctx2.text
    # execute was called exactly 4 times (key lookup only, no assembly)
    assert db.execute.call_count == 4


@pytest.mark.asyncio
async def test_build_business_context_cache_miss_on_id_change():
    """Cache key changes when max_order_id changes — forcing a re-query."""
    clear_cache()
    db1 = _build_stub_session(max_order_id=500)
    ctx1 = await build_business_context(db1)

    db2 = _build_stub_session(max_order_id=501)
    ctx2 = await build_business_context(db2)

    assert ctx1.cache_key != ctx2.cache_key


@pytest.mark.asyncio
async def test_build_business_context_cache_miss_on_date_change():
    """Cache key changes across UTC dates even when the DB hasn't changed."""
    clear_cache()

    with patch("app.services.business_context.datetime") as mock_dt:
        mock_dt.now.return_value = __import__("datetime").datetime(
            2026, 5, 14, 10, 0, 0,
            tzinfo=__import__("datetime").timezone.utc,
        )
        mock_dt.now.side_effect = None
        db1 = _build_stub_session()
        ctx1 = await build_business_context(db1)

    clear_cache()

    with patch("app.services.business_context.datetime") as mock_dt:
        mock_dt.now.return_value = __import__("datetime").datetime(
            2026, 5, 15, 10, 0, 0,
            tzinfo=__import__("datetime").timezone.utc,
        )
        mock_dt.now.side_effect = None
        db2 = _build_stub_session()
        ctx2 = await build_business_context(db2)

    assert ctx1.cache_key != ctx2.cache_key


@pytest.mark.asyncio
async def test_build_business_context_no_orders():
    """When there are no recent orders, output says so in Turkish."""
    clear_cache()
    db = _build_stub_session(
        recent_orders_count=0,
        recent_revenue_cents=0,
        top_sku_code="",
        top_sku_name="",
        top_sku_qty=0,
    )

    ctx = await build_business_context(db)

    assert "sipariş kaydı yok" in ctx.text


@pytest.mark.asyncio
async def test_build_business_context_bestseller_tag():
    """Bestseller products must carry the ÇOK SATAN tag in the text."""
    clear_cache()
    db = _build_stub_session()

    ctx = await build_business_context(db)

    # MUM-007 is_bestseller=True in default stub
    assert "ÇOK SATAN" in ctx.text
