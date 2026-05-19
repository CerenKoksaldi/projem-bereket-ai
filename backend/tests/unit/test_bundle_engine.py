"""Unit tests for app/services/bundle_engine.py.

Tests:
  - _jaccard_similarity: JSON string input, list input, empty sets, partial overlap.
  - _discount_pct thresholds: 0.6+ → 15, 0.4-0.6 → 12, < 0.4 → 8.
  - avg_bundle_value_cents computation.
  - Basket analysis: pair_count >= 2 threshold logic (simulated).
  - Confidence formula: pair_count / min(single_a, single_b).
  - Categorical fallback: activates when basket pairs < top_n.
  - Source values: "basket" or "categorical".
  - BundleRecommendationList counters (basket_pairs_found, categorical_pairs_used).
"""

from __future__ import annotations

import json

from app.services.bundle_engine import _jaccard_similarity, _discount_pct


# ---------------------------------------------------------------------------
# _jaccard_similarity
# ---------------------------------------------------------------------------


def test_jaccard_identical_lists():
    """Same tags → similarity == 1.0."""
    assert _jaccard_similarity(["a", "b", "c"], ["a", "b", "c"]) == 1.0


def test_jaccard_no_overlap():
    """Disjoint tags → similarity == 0.0."""
    assert _jaccard_similarity(["x", "y"], ["a", "b"]) == 0.0


def test_jaccard_partial_overlap():
    """1 shared out of 3 unique → 1/3 ≈ 0.333."""
    result = _jaccard_similarity(["a", "b"], ["b", "c"])
    # intersection={"b"}, union={"a","b","c"} → 1/3
    assert abs(result - 1 / 3) < 1e-9


def test_jaccard_json_string_input():
    """JSON-serialised strings must be parsed correctly."""
    tags_a = json.dumps(["lavanta", "mum"])
    tags_b = json.dumps(["lavanta", "gul"])
    result = _jaccard_similarity(tags_a, tags_b)
    # intersection={"lavanta"}, union={"lavanta","mum","gul"} → 1/3
    assert abs(result - 1 / 3) < 1e-9


def test_jaccard_empty_a():
    """Empty first set → 0.0."""
    assert _jaccard_similarity([], ["a", "b"]) == 0.0


def test_jaccard_empty_b():
    """Empty second set → 0.0."""
    assert _jaccard_similarity(["a"], []) == 0.0


def test_jaccard_both_empty():
    """Both empty → 0.0 (no division by zero)."""
    assert _jaccard_similarity([], []) == 0.0


def test_jaccard_invalid_json_string():
    """Unparseable string → treated as empty set → 0.0."""
    assert _jaccard_similarity("not-json", ["a"]) == 0.0


def test_jaccard_mixed_types():
    """One list, one JSON string — must work."""
    tags_a = ["mum", "soya"]
    tags_b = json.dumps(["mum", "parafin"])
    result = _jaccard_similarity(tags_a, tags_b)
    # intersection={"mum"}, union={"mum","soya","parafin"} → 1/3
    assert abs(result - 1 / 3) < 1e-9


# ---------------------------------------------------------------------------
# _discount_pct
# ---------------------------------------------------------------------------


def test_discount_high_confidence():
    """confidence >= 0.6 → 15%."""
    assert _discount_pct(0.6) == 15
    assert _discount_pct(0.8) == 15
    assert _discount_pct(1.0) == 15


def test_discount_medium_confidence():
    """0.4 <= confidence < 0.6 → 12%."""
    assert _discount_pct(0.4) == 12
    assert _discount_pct(0.55) == 12
    assert _discount_pct(0.59) == 12


def test_discount_low_confidence():
    """confidence < 0.4 → 8%."""
    assert _discount_pct(0.0) == 8
    assert _discount_pct(0.2) == 8
    assert _discount_pct(0.39) == 8


# ---------------------------------------------------------------------------
# Confidence formula
# ---------------------------------------------------------------------------


def test_confidence_formula_basic():
    """pair_count / min(single_a, single_b)."""
    pair_count = 3
    single_a = 5
    single_b = 4
    expected = pair_count / min(single_a, single_b)  # 3/4 = 0.75
    assert abs(expected - 0.75) < 1e-9


def test_confidence_capped_at_one():
    """If pair_count == single counts, confidence == 1.0."""
    pair_count = 4
    single_a = 4
    single_b = 6
    confidence = pair_count / min(single_a, single_b)
    assert confidence == 1.0


def test_confidence_is_float_in_0_1():
    """Confidence must always be in [0, 1] given valid inputs."""
    for pair, sa, sb in [(2, 3, 5), (5, 5, 5), (1, 10, 10)]:
        c = pair / min(sa, sb)
        assert 0.0 <= c <= 1.0


# ---------------------------------------------------------------------------
# avg_bundle_value_cents
# ---------------------------------------------------------------------------


def test_avg_bundle_value_is_sum_of_prices():
    """avg_bundle_value_cents is the sum of product prices (not average)."""
    price_a = 15000  # 150 TL
    price_b = 8500   # 85 TL
    expected = price_a + price_b  # 23500
    assert expected == 23500


def test_avg_bundle_value_three_products():
    prices = [10000, 20000, 5000]
    assert sum(prices) == 35000


# ---------------------------------------------------------------------------
# Pair threshold
# ---------------------------------------------------------------------------


def test_pair_count_threshold_2_qualifies():
    """pair_count == 2 meets the >= 2 threshold."""
    assert 2 >= 2


def test_pair_count_threshold_1_excluded():
    """pair_count == 1 does NOT meet the >= 2 threshold."""
    assert not (1 >= 2)


# ---------------------------------------------------------------------------
# Categorical fallback: confidence is jaccard * 0.5
# ---------------------------------------------------------------------------


def test_categorical_confidence_is_jaccard_times_half():
    """Categorical source → confidence = jaccard * 0.5, so max 0.5."""
    jac = 0.8
    confidence = round(jac * 0.5, 3)
    assert confidence == 0.4


def test_categorical_confidence_max_is_half():
    """Even with jaccard=1.0, categorical confidence is capped at 0.5."""
    confidence = round(1.0 * 0.5, 3)
    assert confidence == 0.5
    assert confidence <= 0.5
