"""Unit tests for app/services/listing_generator.parse_ai_listing_output.

Four required cases:
  (a) Parse a well-formed sample output → all 4 fields present
  (b) Tolerate extra blank lines and trailing whitespace
  (c) SEO keywords properly split, lowercase, hyphenated
  (d) Missing section → returns empty string / empty list, does not crash
"""

from __future__ import annotations

import pytest

from app.services.listing_generator import parse_ai_listing_output

# ---------------------------------------------------------------------------
# Sample well-formed AI output
# ---------------------------------------------------------------------------

_WELL_FORMED = """\
## BAŞLIK
El Yapımı Lavanta Soya Mumu – 40 Saatlik Ferahlık

## KISA AÇIKLAMA
Lavanta esansiyel yağından üretilmiş, veganlara uygun el yapımı soya mumu.

## UZUN AÇIKLAMA
Doğanın sakinleştirici gücünü evinize taşıyan bu özel mum, yüzde yüz soya mumundan özenle yapılmıştır.
Her parça, deneyimli ellerce dökülmüş ve doğal lavanta esansiyel yağıyla zenginleştirilmiştir.
40 saatlik yanma süresiyle hem ekonomik hem de çevre dostudur.
Meditasyon, yoga ve günlük rahatlama anlarınız için mükemmel bir eşlik sunmaktadır.

## SEO ETİKETLERİ
el-yapımı, soya-mumu, lavanta, vegan-mum, doğal-mum, aromaterapi, meditasyon-mumu, hediye-mum
"""


# ---------------------------------------------------------------------------
# (a) Well-formed output → all 4 fields present
# ---------------------------------------------------------------------------


def test_parse_well_formed_all_fields():
    result = parse_ai_listing_output(_WELL_FORMED)

    assert isinstance(result, dict)
    assert "name" in result
    assert "short_description" in result
    assert "long_description" in result
    assert "seo_keywords" in result

    assert "Lavanta" in result["name"]
    assert "veganlara" in result["short_description"]
    assert "soya mumundan" in result["long_description"]
    assert len(result["seo_keywords"]) == 8


def test_parse_well_formed_name_is_single_line():
    result = parse_ai_listing_output(_WELL_FORMED)
    assert "\n" not in result["name"]


def test_parse_well_formed_keywords_are_list_of_strings():
    result = parse_ai_listing_output(_WELL_FORMED)
    assert isinstance(result["seo_keywords"], list)
    for kw in result["seo_keywords"]:
        assert isinstance(kw, str)


# ---------------------------------------------------------------------------
# (b) Tolerate extra blank lines and trailing whitespace
# ---------------------------------------------------------------------------

_EXTRA_WHITESPACE = (
    "\n\n## BAŞLIK   \n"
    "  Bergamot Banyo Seti  \n\n\n"
    "## KISA AÇIKLAMA\n"
    "  Ferahlatıcı bergamot aromalı el yapımı banyo seti.  \n\n"
    "## UZUN AÇIKLAMA\n"
    "Uzun bir açıklama paragrafı burada yer alır.\n\n"
    "## SEO ETİKETLERİ\n"
    "bergamot, banyo-seti, el-yapımı, doğal, hediye, aromaterapi, ferahlatıcı, sabun\n"
)


def test_tolerate_extra_blank_lines():
    result = parse_ai_listing_output(_EXTRA_WHITESPACE)
    assert result["name"] != ""
    assert "Bergamot" in result["name"]


def test_tolerate_trailing_whitespace_in_short_desc():
    result = parse_ai_listing_output(_EXTRA_WHITESPACE)
    # Leading/trailing whitespace should be stripped
    assert result["short_description"] == result["short_description"].strip()


def test_tolerate_extra_blank_lines_keywords_count():
    result = parse_ai_listing_output(_EXTRA_WHITESPACE)
    assert len(result["seo_keywords"]) == 8


# ---------------------------------------------------------------------------
# (c) SEO keywords — split, lowercase, hyphenated
# ---------------------------------------------------------------------------


def test_seo_keywords_are_lowercase():
    raw = (
        "## BAŞLIK\nTest Ürün\n"
        "## KISA AÇIKLAMA\nKısa açıklama.\n"
        "## UZUN AÇIKLAMA\nUzun açıklama.\n"
        "## SEO ETİKETLERİ\n"
        "El Yapımı, Doğal Mum, Lavanta Koku, Vegan, Hediye, Organik, Soya, Aromaterapi\n"
    )
    result = parse_ai_listing_output(raw)
    for kw in result["seo_keywords"]:
        assert kw == kw.lower(), f"Keyword not lowercase: {kw!r}"


def test_seo_keywords_spaces_replaced_with_hyphens():
    raw = (
        "## BAŞLIK\nTest Ürün\n"
        "## KISA AÇIKLAMA\nKısa açıklama.\n"
        "## UZUN AÇIKLAMA\nUzun açıklama.\n"
        "## SEO ETİKETLERİ\n"
        "el yapimi, dogal mum, lavanta koku, vegan, hediye, organik, soya, aromaterapi\n"
    )
    result = parse_ai_listing_output(raw)
    for kw in result["seo_keywords"]:
        assert " " not in kw, f"Keyword contains space: {kw!r}"


def test_seo_keywords_split_count():
    raw = (
        "## BAŞLIK\nTest\n"
        "## KISA AÇIKLAMA\nAçıklama.\n"
        "## UZUN AÇIKLAMA\nUzun.\n"
        "## SEO ETİKETLERİ\n"
        "bir, iki, üç, dört, beş, altı, yedi, sekiz\n"
    )
    result = parse_ai_listing_output(raw)
    assert len(result["seo_keywords"]) == 8


# ---------------------------------------------------------------------------
# (d) Missing section → empty string / empty list, does not crash
# ---------------------------------------------------------------------------


def test_missing_seo_section_returns_empty_list():
    raw = (
        "## BAŞLIK\nSadece Başlık\n"
        "## KISA AÇIKLAMA\nBir açıklama.\n"
        "## UZUN AÇIKLAMA\nUzun açıklama metni.\n"
    )
    result = parse_ai_listing_output(raw)
    assert result["seo_keywords"] == []


def test_missing_long_desc_returns_empty_string():
    raw = (
        "## BAŞLIK\nSadece Başlık\n"
        "## KISA AÇIKLAMA\nBir açıklama.\n"
        "## SEO ETİKETLERİ\nbir, iki, üç, dört, beş, altı, yedi, sekiz\n"
    )
    result = parse_ai_listing_output(raw)
    assert result["long_description"] == ""


def test_completely_empty_input_does_not_crash():
    result = parse_ai_listing_output("")
    assert result["name"] == ""
    assert result["short_description"] == ""
    assert result["long_description"] == ""
    assert result["seo_keywords"] == []


def test_no_headings_returns_all_empty():
    result = parse_ai_listing_output("Bu bir başlık içermeyen metin.")
    assert result["name"] == ""
    assert result["seo_keywords"] == []
