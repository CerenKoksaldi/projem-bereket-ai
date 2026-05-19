"""Unit tests for app/ai/prompts/pazaryeri_optimize.py.

Tests:
  (a) TEMPLATE_ID and TEMPLATE_VERSION constants are present and non-empty
  (b) DEFAULT_MAX_TOKENS and DEFAULT_TEMPERATURE constants exist with valid values
  (c) build_prompt contains the product name
  (d) build_prompt contains all 3 platform names
  (e) build_prompt has the 3 required Turkish section headings
  (f) build_prompt with an empty platforms list does not crash
"""

from __future__ import annotations

import pytest

from app.ai.prompts.pazaryeri_optimize import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)

_SAMPLE_PLATFORMS = [
    {
        "name": "Trendyol",
        "commission_rate": 0.18,
        "listing_price_cents": 15000,
        "listing_stock": 30,
        "sale_count_30d": 20,
        "view_count_30d": 400,
    },
    {
        "name": "Hepsiburada",
        "commission_rate": 0.15,
        "listing_price_cents": 15450,
        "listing_stock": 18,
        "sale_count_30d": 12,
        "view_count_30d": 240,
    },
    {
        "name": "N11",
        "commission_rate": 0.12,
        "listing_price_cents": 14700,
        "listing_stock": 12,
        "sale_count_30d": 8,
        "view_count_30d": 160,
    },
]


def _make_prompt(**overrides) -> str:
    kwargs = dict(
        product_name="Lavanta Mumları Seti",
        product_category="Ev Dekorasyonu",
        platforms=_SAMPLE_PLATFORMS,
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------


def test_template_id_present():
    assert TEMPLATE_ID == "pazaryeri-optimize"


def test_template_version_present():
    assert TEMPLATE_VERSION == "2026-05-14"
    assert len(TEMPLATE_VERSION) > 0


def test_max_tokens_constant():
    assert isinstance(DEFAULT_MAX_TOKENS, int)
    assert DEFAULT_MAX_TOKENS > 0


def test_temperature_constant():
    assert isinstance(DEFAULT_TEMPERATURE, float)
    assert 0.0 <= DEFAULT_TEMPERATURE <= 1.0


# ---------------------------------------------------------------------------
# Prompt content
# ---------------------------------------------------------------------------


def test_prompt_contains_product_name():
    result = _make_prompt(product_name="Özel Gül Sabunu")
    assert "Özel Gül Sabunu" in result


def test_prompt_contains_all_three_platform_names():
    result = _make_prompt()
    assert "Trendyol" in result
    assert "Hepsiburada" in result
    assert "N11" in result


def test_prompt_has_required_turkish_headings():
    """The three required Turkish section headings must appear in the output."""
    result = _make_prompt()
    assert "ANALİZ" in result
    assert "ÖNERİ" in result
    assert "BEKLENEN KAZANÇ" in result


def test_prompt_has_turkish_language_rule():
    result = _make_prompt()
    assert "DİL KURALI" in result
    assert "Türkçe" in result


def test_prompt_contains_product_category():
    result = _make_prompt(product_category="Mutfak Aksesuarları")
    assert "Mutfak Aksesuarları" in result


def test_build_prompt_with_empty_platforms_does_not_crash():
    """An empty platforms list must not raise any exception."""
    result = build_prompt(
        product_name="Test Ürünü",
        product_category="Test Kategori",
        platforms=[],
    )
    assert isinstance(result, str)
    assert len(result) > 0


def test_prompt_is_nonempty_string():
    result = _make_prompt()
    assert isinstance(result, str)
    assert len(result) > 100
