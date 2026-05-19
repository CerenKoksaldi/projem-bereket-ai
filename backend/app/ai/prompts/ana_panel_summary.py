"""AI prompt template for the Ana Panel özet (summary) feature.

Ported from ``C:\\Users\\ceren\\BereketAI\\llm_service.py`` — function
``ana_panel_ozeti_ai`` (line 151).

This module is text-only.  Do NOT import the Groq client here.

The prompt is sent as a ``user`` message (not a ``system`` message) — same
as the original v1 implementation.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "ana-panel-ozeti"
TEMPLATE_VERSION = "2026-05-14"
DEFAULT_MAX_TOKENS = 500
DEFAULT_TEMPERATURE = 0.3

# Period label mapping: period key → Turkish display label
_PERIOD_LABELS: dict[str, str] = {
    "7d": "Son 7 Gün",
    "30d": "Son 30 Gün",
    "all": "Tüm Zamanlar",
}


def build_prompt(
    ciro: float,
    iade_orani: float,
    kritik_stok: int,
    nakit_omru: int,
    period_label: str,
) -> str:
    """Build the user-role AI prompt for the Ana Panel özet.

    Args:
        ciro:         Total revenue for the period in TL (float).
        iade_orani:   Return rate as a percentage (0–100).
        kritik_stok:  Number of products below critical stock threshold.
        nakit_omru:   Cash runway estimate in days.
        period_label: Human-readable period string (e.g. "Son 30 Gün").

    Returns:
        A single string ready to pass as a ``user`` role message to Groq.
    """
    return (
        USLUP_GUARD + "\n\n"
        f"Sen 'BereketAI'sın. İşletme sahibi panele girdiği anda ona "
        f"{period_label} verilerine dayanarak hızlı bir durum özeti vereceksin.\n"
        "\n"
        "ANLIK VERİLER:\n"
        f"- İncelenen Dönem: {period_label}\n"
        f"- Ciro: {ciro:,.2f} TL\n"
        f"- İade Oranı: %{iade_orani:.1f}\n"
        f"- Kritik Stoklu Ürün Sayısı: {kritik_stok} Adet\n"
        f"- Nakit Dayanıklılığı (Kasa Ömrü): {nakit_omru} Gün\n"
        "\n"
        "GÖREV:\n"
        "1. Sadece 3-4 cümle kullanarak durumu özetle.\n"
        "2. Verilerdeki en kritik riski mutlaka belirt.\n"
        "3. Giriş veya selamlama yapma, doğrudan profesyonel bir finans diliyle "
        "analize başla. Yabancı kelime kullanma.\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )


def period_to_label(period: str) -> str:
    """Convert a period key to a Turkish display label.

    Falls back to the raw period string if the key is unrecognised.
    """
    return _PERIOD_LABELS.get(period, period)
