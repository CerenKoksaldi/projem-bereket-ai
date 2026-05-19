"""Unit tests for app/ai/prompts/supheli_siparis.py.

Tests:
  (a) build_prompt returns a non-empty Turkish string
  (b) ratio calculation is embedded in the prompt
  (c) missing city/payment defaults to 'bilinmiyor'
  (d) zero avg_basket does not divide by zero (ratio defaults to 1.0)
  (e) all key order fields appear in the output
"""

from __future__ import annotations

import pytest

from app.ai.prompts.supheli_siparis import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)


def _base_prompt(**overrides) -> str:
    kwargs = dict(
        order_id="ORD-001",
        total_tl=500.0,
        avg_basket_tl=250.0,
        item_count=3,
        customer_order_count=2,
        city="Istanbul",
        payment_method="Kredi Karti",
        status="beklemede",
        items_summary="2x Lavanta Mumu (150 TL), 1x Gül Sabunu (200 TL)",
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)  # type: ignore[arg-type]


def test_prompt_is_nonempty_string():
    result = _base_prompt()
    assert isinstance(result, str)
    assert len(result) > 100


def test_prompt_contains_order_id():
    result = _base_prompt(order_id="ORD-999")
    assert "ORD-999" in result


def test_prompt_contains_ratio():
    """total 500 / avg 250 = 2.0x — should appear in prompt."""
    result = _base_prompt(total_tl=500.0, avg_basket_tl=250.0)
    assert "2.0x" in result


def test_ratio_rounds_to_one_decimal():
    """total 100 / avg 300 = 0.333... → formatted as 0.3x."""
    result = _base_prompt(total_tl=100.0, avg_basket_tl=300.0)
    assert "0.3x" in result


def test_zero_avg_basket_does_not_raise():
    """If avg_basket_tl is 0, ratio defaults to 1.0 without ZeroDivisionError."""
    result = _base_prompt(avg_basket_tl=0.0)
    assert "1.0x" in result


def test_missing_city_uses_bilinmiyor():
    result = _base_prompt(city=None)
    assert "bilinmiyor" in result


def test_missing_payment_uses_bilinmiyor():
    result = _base_prompt(payment_method=None)
    assert "bilinmiyor" in result


def test_prompt_contains_status():
    result = _base_prompt(status="iptal")
    assert "iptal" in result


def test_prompt_contains_items_summary():
    result = _base_prompt(items_summary="5x Test Ürün (99 TL)")
    assert "5x Test Ürün (99 TL)" in result


def test_prompt_contains_turkish_task_headings():
    """The three required section headings must be present."""
    result = _base_prompt()
    assert "RİSK SKORU" in result
    assert "ŞÜPHELİ İŞARETLER" in result
    assert "ÖNERİLEN EYLEM" in result


def test_template_metadata():
    assert TEMPLATE_ID == "supheli-siparis"
    assert TEMPLATE_VERSION == "2026-05-14"
    assert isinstance(DEFAULT_MAX_TOKENS, int)
    assert DEFAULT_MAX_TOKENS > 0
    assert isinstance(DEFAULT_TEMPERATURE, float)
    assert 0.0 <= DEFAULT_TEMPERATURE <= 1.0
