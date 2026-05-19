"""Unit tests for app/ai/prompts/bundle_content.py.

Tests:
  - build_prompt returns a list with system + user roles.
  - User message contains PAKET ADI and AÇIKLAMA section headings.
  - Product names are present in the user message.
  - Discount percentage is present in the user message.
  - TEMPLATE_ID and TEMPLATE_VERSION are correct.
  - DEFAULT_MAX_TOKENS and DEFAULT_TEMPERATURE are valid.
"""

from __future__ import annotations

import pytest

from app.ai.prompts.bundle_content import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)


def _base_prompt(**overrides):
    kwargs = dict(
        product_names=["Lavanta Mumu", "Gül Sabunu"],
        avg_bundle_value_cents=23500,
        suggested_discount_pct=12,
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)


def test_build_prompt_returns_list():
    """build_prompt must return a list (messages array)."""
    result = _base_prompt()
    assert isinstance(result, list)


def test_build_prompt_has_system_and_user():
    """Result must contain at least a system and a user message."""
    result = _base_prompt()
    roles = [m["role"] for m in result]
    assert "system" in roles
    assert "user" in roles


def test_user_message_contains_paket_adi():
    """User message must include the PAKET ADI section heading."""
    result = _base_prompt()
    user_content = next(m["content"] for m in result if m["role"] == "user")
    assert "PAKET ADI" in user_content


def test_user_message_contains_aciklama():
    """User message must include the AÇIKLAMA section heading."""
    result = _base_prompt()
    user_content = next(m["content"] for m in result if m["role"] == "user")
    assert "AÇIKLAMA" in user_content


def test_user_message_contains_product_names():
    """Each product name must appear in the user message."""
    names = ["Lavanta Mumu", "Gül Sabunu"]
    result = _base_prompt(product_names=names)
    user_content = next(m["content"] for m in result if m["role"] == "user")
    for name in names:
        assert name in user_content


def test_user_message_contains_discount_pct():
    """Suggested discount percentage must appear in the user message."""
    result = _base_prompt(suggested_discount_pct=15)
    user_content = next(m["content"] for m in result if m["role"] == "user")
    assert "15" in user_content


def test_user_message_contains_bundle_value():
    """avg_bundle_value_cents (in TL) must appear in the user message."""
    result = _base_prompt(avg_bundle_value_cents=30000)  # 300 TL
    user_content = next(m["content"] for m in result if m["role"] == "user")
    assert "300" in user_content


def test_template_id():
    """TEMPLATE_ID must equal 'bundle-content'."""
    assert TEMPLATE_ID == "bundle-content"


def test_template_version():
    """TEMPLATE_VERSION must be a non-empty date string."""
    assert isinstance(TEMPLATE_VERSION, str)
    assert len(TEMPLATE_VERSION) > 0


def test_default_max_tokens_positive_int():
    """DEFAULT_MAX_TOKENS must be a positive integer."""
    assert isinstance(DEFAULT_MAX_TOKENS, int)
    assert DEFAULT_MAX_TOKENS > 0


def test_default_temperature_valid_range():
    """DEFAULT_TEMPERATURE must be in [0.0, 1.0]."""
    assert isinstance(DEFAULT_TEMPERATURE, float)
    assert 0.0 <= DEFAULT_TEMPERATURE <= 1.0


def test_system_message_is_turkish():
    """System message must be non-empty and contain Turkish content."""
    result = _base_prompt()
    system_content = next(m["content"] for m in result if m["role"] == "system")
    assert len(system_content) > 10
    # Check for a Turkish keyword
    assert "Türkçe" in system_content
