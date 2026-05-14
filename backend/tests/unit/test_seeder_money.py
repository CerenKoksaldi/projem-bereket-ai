"""Unit tests: money conversion in seeds.seeder.

Confirms that the to_cents() helper handles known CSV values correctly,
including the spec's canonical example: MUM-001 price_tl=259.86 → 25986 cents.
"""

from seeds.seeder import read_csv, to_cents


def test_canonical_cents_conversion():
    """259.86 TL must convert to exactly 25986 cents (spec §3)."""
    assert to_cents("259.86") == 25986


def test_half_even_rounding():
    """ROUND_HALF_EVEN: 0.5 cent rounds to 0 (banker's rounding — 0 is the nearest even digit)."""
    # Decimal("0.005") * 100 = Decimal("0.500")
    # quantize(Decimal("1"), ROUND_HALF_EVEN) → 0  (nearest even integer for .5 is 0)
    assert to_cents("0.005") == 0
    # 0.015 TL → 1.5 cents → rounds to 2 (nearest even)
    assert to_cents("0.015") == 2
    # 0.025 TL → 2.5 cents → rounds to 2 (nearest even)
    assert to_cents("0.025") == 2


def test_zero_discount_tl():
    """0.0 TL converts to 0 cents."""
    assert to_cents("0.0") == 0


def test_integer_value():
    """Whole-number TL values work: 100 → 10000 cents."""
    assert to_cents("100") == 10000


def test_mum001_price_from_csv():
    """MUM-001 price_tl in the actual CSV must yield 25986 cents."""
    product_rows = read_csv("products.csv")
    mum001 = next(r for r in product_rows if r["product_id"].strip() == "MUM-001")
    cents = to_cents(mum001["price_tl"])
    assert cents == 25986, f"MUM-001 price_tl={mum001['price_tl']!r} → {cents} cents, expected 25986"


def test_mum001_cost_from_csv():
    """MUM-001 cost_tl=79.91 must yield 7991 cents."""
    product_rows = read_csv("products.csv")
    mum001 = next(r for r in product_rows if r["product_id"].strip() == "MUM-001")
    cents = to_cents(mum001["cost_tl"])
    assert cents == 7991, f"MUM-001 cost_tl={mum001['cost_tl']!r} → {cents} cents, expected 7991"


def test_no_float_used():
    """to_cents must never return a float."""
    result = to_cents("259.86")
    assert isinstance(result, int)
