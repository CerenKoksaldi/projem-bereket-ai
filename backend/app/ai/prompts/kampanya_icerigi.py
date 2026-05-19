"""Kampanya içerik üretim prompt'u.

Ported from C:\\Users\\ceren\\BereketAI\\llm_service.py — function
``kampanya_icerigi_uret_ai`` (line 286).
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "kampanya-icerigi"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 600
DEFAULT_TEMPERATURE = 0.7


def build_prompt(
    *,
    occasion_name: str,
    occasion_date: str,
    days_until: int,
    top_products: list[dict[str, str | int]],
    critical_stock_count: int,
) -> str:
    """Build the user-role message for the campaign content draft."""
    products_block_lines: list[str] = []
    if top_products:
        for tp in top_products:
            products_block_lines.append(
                f"- {tp.get('name', 'Ürün')} "
                f"(stok: {tp.get('stock_quantity', '?')}, "
                f"kategori: {tp.get('category', '?')})"
            )
    else:
        products_block_lines.append("- Belirgin bir bestseller yok.")

    products_block = "\n".join(products_block_lines)

    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Kampanya İçerik Uzmanısın.\n"
        "Türk e-ticaret KOBİ'si için sosyal medya ve e-posta kampanya brief'leri yazıyorsun.\n"
        "\n"
        f"Fırsat: {occasion_name}\n"
        f"Tarih: {occasion_date} ({days_until} gün sonra)\n"
        f"Kritik stok ürün sayısı: {critical_stock_count}\n"
        "\n"
        "Öne çıkacak ürünler:\n"
        f"{products_block}\n"
        "\n"
        "GÖREV: 3 paragraflık kampanya brief'i yaz.\n"
        "1. Başlık önerisi: e-posta konu satırı için 1 cümlelik dikkat çekici başlık.\n"
        "2. Hero metni: ana sayfa veya e-posta açılış için 2-3 cümle, müşteriye 2. tekil hitap.\n"
        "3. CTA: Net bir aksiyon çağrısı, kampanya tarihi ve aciliyet hissi içersin.\n"
        "\n"
        "Türkçe yaz, esnaf dilinden uzak ama samimi olsun. Yabancı kelime kullanma.\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
