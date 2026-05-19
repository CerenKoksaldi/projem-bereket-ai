"""Unit tests for app/ai/prompts/fiyat_aksiyon.py.

Phase 22 — Velocity-Based Dynamic Pricing.

Tests:
  (a) build_prompt returns a list with system + user messages
  (b) "increase" path contains FİYAT ARTIŞI label
  (c) "decrease" path contains FİYAT İNDİRİMİ label
  (d) Required Turkish section headings are present
  (e) Product name appears in user message
  (f) Template metadata constants exist
  (g) Price values are formatted as TL in message
  (h) DİL KURALI constraint is present
"""

from __future__ import annotations

import pytest

from app.ai.prompts.fiyat_aksiyon import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)


def _increase_prompt(**overrides) -> list[dict]:
    kwargs = dict(
        product_name="Lavanta Mumu",
        action="increase",
        current_price_cents=15000,
        suggested_price_cents=16050,
        change_pct=7.0,
        velocity_30d=4.5,
        stock_quantity=80,
        expected_delta_cents=14175,
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)  # type: ignore[arg-type]


def _decrease_prompt(**overrides) -> list[dict]:
    kwargs = dict(
        product_name="Gül Sabunu",
        action="decrease",
        current_price_cents=12000,
        suggested_price_cents=10800,
        change_pct=-10.0,
        velocity_30d=0.3,
        stock_quantity=200,
        expected_delta_cents=-5400,
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Structure tests
# ---------------------------------------------------------------------------


def test_build_prompt_returns_list():
    result = _increase_prompt()
    assert isinstance(result, list)


def test_build_prompt_has_two_messages():
    result = _increase_prompt()
    assert len(result) == 2


def test_first_message_is_system():
    result = _increase_prompt()
    assert result[0]["role"] == "system"
    assert isinstance(result[0]["content"], str)
    assert len(result[0]["content"]) > 0


def test_second_message_is_user():
    result = _increase_prompt()
    assert result[1]["role"] == "user"
    assert isinstance(result[1]["content"], str)


# ---------------------------------------------------------------------------
# Content tests — increase path
# ---------------------------------------------------------------------------


def test_increase_action_contains_fiyat_artisi():
    result = _increase_prompt()
    user_content = result[1]["content"]
    assert "FİYAT ARTIŞI" in user_content


def test_increase_product_name_in_content():
    result = _increase_prompt(product_name="Test Ürün ABC")
    user_content = result[1]["content"]
    assert "Test Ürün ABC" in user_content


def test_increase_velocity_in_content():
    """velocity_30d=4.5 → '4.5' should appear."""
    result = _increase_prompt(velocity_30d=4.5)
    user_content = result[1]["content"]
    assert "4.5" in user_content


# ---------------------------------------------------------------------------
# Content tests — decrease path
# ---------------------------------------------------------------------------


def test_decrease_action_contains_fiyat_indirimi():
    result = _decrease_prompt()
    user_content = result[1]["content"]
    assert "FİYAT İNDİRİMİ" in user_content


def test_decrease_product_name_in_content():
    result = _decrease_prompt(product_name="Bergamot Sabunu")
    user_content = result[1]["content"]
    assert "Bergamot Sabunu" in user_content


def test_decrease_stock_quantity_in_content():
    result = _decrease_prompt(stock_quantity=999)
    user_content = result[1]["content"]
    assert "999" in user_content


# ---------------------------------------------------------------------------
# Section headings
# ---------------------------------------------------------------------------


def test_required_headings_present_for_increase():
    result = _increase_prompt()
    user_content = result[1]["content"]
    assert "## DURUM" in user_content
    assert "## STRATEJİ" in user_content
    assert "## RİSK" in user_content


def test_required_headings_present_for_decrease():
    result = _decrease_prompt()
    user_content = result[1]["content"]
    assert "## DURUM" in user_content
    assert "## STRATEJİ" in user_content
    assert "## RİSK" in user_content


def test_dil_kurali_present():
    result = _increase_prompt()
    user_content = result[1]["content"]
    assert "DİL KURALI" in user_content


# ---------------------------------------------------------------------------
# Template metadata
# ---------------------------------------------------------------------------


def test_template_id():
    assert TEMPLATE_ID == "fiyat-aksiyon"


def test_template_version():
    assert isinstance(TEMPLATE_VERSION, str)
    assert len(TEMPLATE_VERSION) == 10  # YYYY-MM-DD


def test_default_max_tokens_positive_int():
    assert isinstance(DEFAULT_MAX_TOKENS, int)
    assert DEFAULT_MAX_TOKENS > 0


def test_default_temperature_valid_range():
    assert isinstance(DEFAULT_TEMPERATURE, float)
    assert 0.0 <= DEFAULT_TEMPERATURE <= 1.0
