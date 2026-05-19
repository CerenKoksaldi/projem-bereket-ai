"""Rakip Radarı AI prompt template.

Ported from ``C:\\Users\\ceren\\BereketAI\\llm_service.py`` —
function ``rakip_fiyat_stratejisi_ai`` (line 399).

Do NOT call the LLM from this module. This module is text-only.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD
from app.schemas.competitor_match import CompetitorMatchResult

TEMPLATE_ID = "rakip-strateji"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 600
DEFAULT_TEMPERATURE = 0.3


def build_prompt(match_result: CompetitorMatchResult) -> str:
    """Build the user-role message from match data.

    Produces the Turkish-language competitive analysis prompt that is
    passed directly to Groq as the ``user`` role message.

    Args:
        match_result: The structured match result from ``find_matches()``.

    Returns:
        A single string ready to use as the Groq user message.
    """
    if not match_result.competitors:
        return (
            USLUP_GUARD + "\n\n"
            "GÖREV: Bu ürün için aynı kategoride spesifik bir rakip verisi bulunmuyor. "
            "Fiyat karşılaştırması uydurmadan, sadece bu ürün tipinin genel pazar dinamikleri "
            "ve KOBİ için konumlandırma stratejisi hakkında 2 cümlelik kısa bir değerlendirme yap."
        )

    p = match_result.our_product
    our_price_tl = p.price_cents / 100.0
    our_materials = ", ".join(p.materials) if p.materials else "Belirtilmemiş"
    our_scent = p.scent or "Belirtilmemiş"

    competitor_lines: list[str] = []
    for c in match_result.competitors:
        price_tl = c.price_cents / 100.0
        materials_str = ", ".join(c.materials) if c.materials else "Belirtilmemiş"
        scent_str = c.scent or "Belirtilmemiş"
        rating_str = f"{c.rating_avg:.1f}" if c.rating_avg is not None else "Yok"
        competitor_lines.append(
            f"- {c.product_name} ({c.source_site}): "
            f"Fiyat {price_tl:.2f} TL, "
            f"Malzeme: {materials_str}, "
            f"Koku: {scent_str}, "
            f"Puan: {rating_str}"
        )

    competitors_block = (
        "\n".join(competitor_lines)
        if competitor_lines
        else "- Karşılaştırılabilir rakip bulunamadı."
    )

    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Rekabet Zekası Uzmanısın.\n"
        "Türkiye e-ticaret pazarında faaliyet gösteren bir KOBİ için rakip analizi yapıyorsun.\n"
        "\n"
        f"Bizim Ürün: {p.name}, "
        f"Fiyat: {our_price_tl:.2f} TL, "
        f"Malzeme: {our_materials}, "
        f"Koku: {our_scent}\n"
        "\n"
        "Bulunan Rakipler:\n"
        f"{competitors_block}\n"
        "\n"
        "GÖREV (3 başlıkla, kısa ve direkt):\n"
        "1. FİYAT POZİSYONU: Bizim fiyatımız piyasada nerede duruyor? "
        "Zam mı yapmalı, indirmeli mi, sabit mi tutmalı?\n"
        "2. FARK YARATAN KALİTE: Rakiplere göre öne çıkarılabilecek malzeme "
        "veya içerik avantajımız var mı?\n"
        "3. ACİL AKSİYON: Bu hafta yapılabilecek tek somut adım ne?\n"
        "\n"
        "Türkçe, esnafın anlayacağı dilde yaz. Yabancı kelime kullanma.\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
