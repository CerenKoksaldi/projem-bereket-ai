"""Unit tests for app/ai/prompts/urun_listing.py.

Faz 2: build_prompt now accepts an `attributes` dict instead of named
mum-specific kwargs (scent, burn_time_hours, dimensions_*). Tests are
adjusted to the new signature.

Six required cases:
  (a) TEMPLATE_ID and TEMPLATE_VERSION are correct
  (b) DEFAULT_MAX_TOKENS == 800, DEFAULT_TEMPERATURE == 0.7
  (c) Output format constraints present (4 headings, DİL KURALI, 6 etiket)
  (d) build_prompt with minimal input (only category) does not crash
  (e) target_audience appears in prompt when provided
  (f) Mum special-case: category="Mum" mentions burn time / scent
"""

from __future__ import annotations

from app.ai.prompts.urun_listing import (
    DEFAULT_MAX_TOKENS,
    DEFAULT_TEMPERATURE,
    TEMPLATE_ID,
    TEMPLATE_VERSION,
    build_prompt,
)


# ---------------------------------------------------------------------------
# (a) Template metadata
# ---------------------------------------------------------------------------


def test_template_id():
    assert TEMPLATE_ID == "urun-listing"


def test_template_version():
    assert TEMPLATE_VERSION == "2026-05-15"


# ---------------------------------------------------------------------------
# (b) Constants
# ---------------------------------------------------------------------------


def test_default_max_tokens_is_800():
    assert DEFAULT_MAX_TOKENS == 800


def test_default_temperature_is_0_7():
    assert DEFAULT_TEMPERATURE == 0.7


# ---------------------------------------------------------------------------
# (c) Output format constraints
# ---------------------------------------------------------------------------


def _full_prompt(**overrides) -> str:
    kwargs = dict(
        category="Mum",
        attributes={
            "scent": "Lavanta",
            "burn_time_hours": 40,
            "dimensions": {"diameter_cm": 8, "height_cm": 10},
        },
        materials=["soya mumu", "esansiyel yag"],
        weight_grams=200,
        is_vegan=True,
        is_handmade=True,
        target_audience="meditasyon yapanlar",
    )
    kwargs.update(overrides)
    return build_prompt(**kwargs)


def test_all_four_headings_present():
    result = _full_prompt()
    assert "## BAŞLIK" in result
    assert "## KISA AÇIKLAMA" in result
    assert "## UZUN AÇIKLAMA" in result
    assert "## SEO ETİKETLERİ" in result


def test_dil_kurali_constraint_present():
    result = _full_prompt()
    assert "DİL KURALI" in result


def test_seo_6_tags_constraint_present():
    result = _full_prompt()
    assert "6" in result
    assert "TAM 6" in result or "6 etiket" in result


def test_cikti_formati_constraint_present():
    result = _full_prompt()
    assert "ÇIKTI FORMATI" in result


# ---------------------------------------------------------------------------
# (d) Minimal input (only category) does not crash
# ---------------------------------------------------------------------------


def test_minimal_input_does_not_crash():
    result = build_prompt(category="Sabun")
    assert isinstance(result, str)
    assert len(result) > 100
    assert "Sabun" in result


def test_minimal_input_with_explicit_empty_attrs():
    result = build_prompt(
        category="Sabun",
        attributes={},
        materials=[],
        weight_grams=None,
        is_vegan=False,
        is_handmade=False,
        target_audience=None,
    )
    assert isinstance(result, str)
    assert "Sabun" in result


# ---------------------------------------------------------------------------
# (e) target_audience appears in prompt when provided
# ---------------------------------------------------------------------------


def test_target_audience_in_prompt_when_provided():
    result = build_prompt(
        category="Sabun",
        attributes={},
        materials=[],
        is_handmade=True,
        target_audience="yeni anneler",
    )
    assert "yeni anneler" in result


def test_target_audience_absent_when_not_provided():
    result = build_prompt(
        category="Sabun",
        attributes={},
        materials=[],
        is_handmade=True,
        target_audience=None,
    )
    assert "Hedef Kitle" not in result


# ---------------------------------------------------------------------------
# (f) Mum special-case
# ---------------------------------------------------------------------------


def test_mum_category_mentions_yanma_suresi():
    result = build_prompt(
        category="Mum",
        attributes={"scent": "Vanilya", "burn_time_hours": 35},
        materials=["beeswax"],
        weight_grams=150,
        is_handmade=True,
    )
    assert "yanma" in result.lower() or "koku" in result.lower()


def test_mum_category_guidance_not_in_sabun():
    """The Mum-specific guidance block must not appear for other categories."""
    result = build_prompt(
        category="Sabun",
        attributes={},
        materials=[],
        is_handmade=True,
    )
    assert "KATEGORİ NOTU (Mum)" not in result


# ---------------------------------------------------------------------------
# Faz 2: attribute label map + nested dict flattening
# ---------------------------------------------------------------------------


def test_attributes_dict_renders_known_labels():
    """Known keys (scent, burn_time_hours) render as Turkish labels."""
    result = build_prompt(
        category="Mum",
        attributes={"scent": "Vanilya", "burn_time_hours": 30},
    )
    assert "Koku: Vanilya" in result
    assert "Yanma Süresi" in result and "30" in result


def test_attributes_unknown_key_falls_back_to_raw_key():
    """Unknown attribute keys still appear in the prompt with the raw key
    as label — proves the system is sector-agnostic."""
    result = build_prompt(
        category="Bilgisayar Parçası",
        attributes={"random_spec": "değer_a"},
    )
    assert "random_spec: değer_a" in result


def test_attributes_nested_dimensions_flatten():
    """Nested dimensions dict is flattened into Çap / Yükseklik lines."""
    result = build_prompt(
        category="Mum",
        attributes={"dimensions": {"diameter_cm": 8, "height_cm": 10}},
    )
    assert "Çap" in result and "8" in result
    assert "Yükseklik" in result and "10" in result
