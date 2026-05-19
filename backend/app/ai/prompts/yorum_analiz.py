"""AI prompt template for the per-product Yorum (Review) Analysis card.

Given a product's last-30-day review bodies (truncated for token-safety)
and a complaint-category breakdown, the model produces a 2-sentence
chronic-issue summary visible in the product detail drawer.

This module is text-only. Do NOT import the Groq client here.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "yorum-analiz"
TEMPLATE_VERSION = "2026-05-16"
DEFAULT_MAX_TOKENS = 300
DEFAULT_TEMPERATURE = 0.3


def _format_complaint_breakdown(counts: dict[str, int]) -> str:
    """Render a Turkish-friendly bullet block of complaint counts."""
    if not counts:
        return "- Şikayet kategorisi tespit edilmedi."
    # Sort descending by count for the most-prominent issues first
    ordered = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    return "\n".join(f"- {cat}: {n} yorum" for cat, n in ordered)


def build_prompt(
    product_name: str,
    review_count: int,
    reviews_text_block: str,
    complaint_breakdown: dict[str, int],
) -> str:
    """Build the user-role prompt for the AI Yorum Özeti card.

    Args:
        product_name: The product name shown to the user.
        review_count: How many reviews were considered (last 30 days).
        reviews_text_block: A bullet list of review bodies (already truncated).
        complaint_breakdown: ``{category: count}`` map (e.g. ``{"logistics": 3}``).

    Returns:
        A single string ready to pass as a ``user`` role message to Groq.
    """
    breakdown_text = _format_complaint_breakdown(complaint_breakdown)

    return (
        USLUP_GUARD + "\n\n"
        "Sen 'BereketAI'sın. Bir e-ticaret işletme sahibine, tek bir ürünün "
        "son 30 günlük müşteri yorumlarını incelediğin için KRONİK BİR "
        "SORUN olup olmadığını söyleyeceksin.\n"
        "\n"
        f"ÜRÜN: {product_name}\n"
        f"İNCELENEN YORUM SAYISI: {review_count}\n"
        "\n"
        "ŞİKAYET KATEGORİSİ KIRILIMI:\n"
        f"{breakdown_text}\n"
        "\n"
        "YORUM ÖRNEKLERİ:\n"
        f"{reviews_text_block}\n"
        "\n"
        "GÖREV:\n"
        "1. Tam 2 cümle yaz — ne daha az, ne daha fazla.\n"
        "2. İlk cümlede tespit ettiğin en önemli kronik sorunu (kargo / "
        "ambalaj / ürün kalitesi / kullanım zorluğu / fiyat algısı) somut "
        "bir oran/sayıyla söyle. Kronik sorun yoksa 'kronik bir şikayet "
        "deseni yok' de.\n"
        "3. İkinci cümlede işletme sahibine bugün uygulayacağı tek bir aksiyon öner.\n"
        "4. Selamlama yapma, ürünü övme, jenerik tavsiye verme.\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
