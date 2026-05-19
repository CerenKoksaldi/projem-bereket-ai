"""Süpheli sipariş risk analizi prompt'u."""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "supheli-siparis"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 500
DEFAULT_TEMPERATURE = 0.3


def build_prompt(
    *,
    order_id: str,
    total_tl: float,
    avg_basket_tl: float,
    item_count: int,
    customer_order_count: int,  # how many orders this customer has
    city: str | None,
    payment_method: str | None,
    status: str,
    items_summary: str,  # "3x Lavanta Mumu (150 TL), 1x..."
) -> str:
    ratio = total_tl / avg_basket_tl if avg_basket_tl else 1.0
    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Sipariş Risk Analisti'sin.\n"
        "Türk e-ticaret KOBİ'si için şüpheli veya riskli siparişleri tespit ediyorsun.\n"
        "\n"
        f"SİPARİŞ: {order_id}\n"
        f"Toplam: {total_tl:,.2f} TL (mağaza ortalamasının {ratio:.1f}x'i)\n"
        f"Ürün kalem sayısı: {item_count}\n"
        f"Müşterinin daha önceki sipariş sayısı: {customer_order_count}\n"
        f"Teslimat şehri: {city or 'bilinmiyor'}\n"
        f"Ödeme yöntemi: {payment_method or 'bilinmiyor'}\n"
        f"Sipariş durumu: {status}\n"
        f"Ürünler: {items_summary}\n"
        "\n"
        "GÖREV: Bu siparişi analiz et ve 3 bölümlü bir risk raporu yaz:\n"
        "1. RİSK SKORU: Düşük / Orta / Yüksek — ve tek cümle gerekçe.\n"
        "2. ŞÜPHELİ İŞARETLER: Varsa 2-3 madde halinde olağandışı durumları say. Yoksa 'Belirgin şüpheli işaret yok' yaz.\n"
        "3. ÖNERİLEN EYLEM: Satıcıya 1 somut eylem öner (örn: telefon doğrulaması, kargoya ver, otomatik onayla).\n"
        "\n"
        "Türkçe yaz. Gereksiz jargon kullanma.\n"
        "\n"
        "ÜSLUP: Önerilerin birer değerlendirmedir; nihai karar işletme sahibine aittir. "
        "Kesin direktif değil, gerekçeli ve seçenekli bir dil kullan "
        "(\"X yapmalısınız\" yerine \"X düşünebilirsiniz, çünkü ...\").\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz."
    )
