"""Unit tests for app/ai/prompts/ongoru_brief.py.

Tests:
  (a) Template id and version exist and are correct
  (b) DEFAULT_MAX_TOKENS == 900, DEFAULT_TEMPERATURE == 0.4
  (c) All four Turkish section headings present in build_prompt output
  (d) Hard language rule ("DİL KURALI") present in output
  (e) build_prompt with empty lists does not crash
  (f) Period label appears in output
  (g) Stockout data appears in output
  (h) Cashflow end balance appears in output
"""

from __future__ import annotations

import pytest

from app.ai.prompts.ongoru_brief import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)


# ---------------------------------------------------------------------------
# Fixtures / helpers
# ---------------------------------------------------------------------------

_STOCKOUT = [
    {"name": "Lavanta Mumu", "days_until_stockout": 3.5, "current_stock": 7},
    {"name": "Gül Sabunu", "days_until_stockout": 9.0, "current_stock": 18},
    {"name": "Bergamot Şampuanı", "days_until_stockout": 12.0, "current_stock": 24},
]

_CHURN = [
    {"customer_email": "ali@example.com", "days_since_last": 90, "total_spent_tl": 1500.0},
    {"customer_email": "ayse@example.com", "days_since_last": 60, "total_spent_tl": 800.0},
]

_CASHFLOW = {
    "end_balance_tl": 25000.0,
    "days_to_danger": 45,
    "total_in_tl": 80000.0,
    "total_out_tl": 60000.0,
}


def _make_prompt(**overrides) -> str:
    kwargs = dict(
        top_stockout=_STOCKOUT,
        top_churn=_CHURN,
        cashflow_summary=_CASHFLOW,
        period_label="Önümüzdeki 30 gün",
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# (a) Template metadata
# ---------------------------------------------------------------------------


def test_template_id():
    assert TEMPLATE_ID == "ongoru-brief"


def test_template_version():
    assert TEMPLATE_VERSION == "2026-05-14"


# ---------------------------------------------------------------------------
# (b) Token and temperature constants
# ---------------------------------------------------------------------------


def test_default_max_tokens_is_900():
    assert DEFAULT_MAX_TOKENS == 900


def test_default_temperature_is_0_4():
    assert DEFAULT_TEMPERATURE == 0.4


# ---------------------------------------------------------------------------
# (c) All four Turkish section headings present
# ---------------------------------------------------------------------------


def test_section_heading_stok_uyarisi():
    result = _make_prompt()
    assert "STOK UYARISI" in result


def test_section_heading_musteri_tutma():
    result = _make_prompt()
    assert "MÜŞTERİ TUTMA" in result


def test_section_heading_nakit_sagligi():
    result = _make_prompt()
    assert "NAKİT SAĞLIĞI" in result


def test_section_heading_oncelik():
    result = _make_prompt()
    assert "ÖNCELİK" in result


# ---------------------------------------------------------------------------
# (d) Hard language rule present
# ---------------------------------------------------------------------------


def test_dil_kurali_present():
    result = _make_prompt()
    assert "DİL KURALI" in result


# ---------------------------------------------------------------------------
# (e) Empty lists do not crash
# ---------------------------------------------------------------------------


def test_empty_stockout_does_not_crash():
    result = build_prompt(
        top_stockout=[],
        top_churn=[],
        cashflow_summary={"end_balance_tl": 0.0, "days_to_danger": None, "total_in_tl": 0.0, "total_out_tl": 0.0},
    )
    assert isinstance(result, str)
    assert len(result) > 50


# ---------------------------------------------------------------------------
# (f) Period label appears in output
# ---------------------------------------------------------------------------


def test_custom_period_label_appears():
    result = _make_prompt(period_label="Bu Hafta")
    assert "Bu Hafta" in result


def test_default_period_label_appears():
    result = build_prompt(
        top_stockout=_STOCKOUT,
        top_churn=_CHURN,
        cashflow_summary=_CASHFLOW,
    )
    assert "Önümüzdeki 30 gün" in result


# ---------------------------------------------------------------------------
# (g) Stockout product names appear
# ---------------------------------------------------------------------------


def test_stockout_product_name_in_prompt():
    result = _make_prompt()
    assert "Lavanta Mumu" in result


# ---------------------------------------------------------------------------
# (h) Cashflow end balance appears
# ---------------------------------------------------------------------------


def test_cashflow_end_balance_in_prompt():
    result = _make_prompt()
    # 25000 TL should appear formatted in the prompt
    assert "25" in result  # at minimum the number appears
