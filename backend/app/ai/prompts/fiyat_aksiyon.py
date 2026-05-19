"""Fiyat aksiyon prompt'u — hıza dayalı dinamik fiyatlandırma.

Phase 22: Velocity-Based Dynamic Pricing.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "fiyat-aksiyon"
TEMPLATE_VERSION = "2026-05-15"

DEFAULT_MAX_TOKENS = 500
DEFAULT_TEMPERATURE = 0.4

_SYSTEM_PROMPT = (
    USLUP_GUARD + "\n\n"
    "Sen bir e-ticaret fiyatlandırma danışmanısın. Türkçe, kısa ve somut yaz."
)


def build_prompt(
    *,
    product_name: str,
    action: str,  # "increase" | "decrease"
    current_price_cents: int,
    suggested_price_cents: int,
    change_pct: float,
    velocity_30d: float,
    stock_quantity: int,
    expected_delta_cents: int,
) -> list[dict]:
    """SSE AI stream için Groq messages listesi döndür.

    Returns:
        list[dict] — [{"role": "system", ...}, {"role": "user", ...}]
    """
    current_price_tl = current_price_cents / 100.0
    suggested_price_tl = suggested_price_cents / 100.0
    expected_delta_tl = expected_delta_cents / 100.0

    if action == "increase":
        action_label = "FİYAT ARTIŞI"
        action_desc = (
            f"Ürünün günlük satış hızı yüksek ({velocity_30d:.1f} adet/gün). "
            f"Fiyatı %{abs(change_pct):.1f} artırarak {suggested_price_tl:,.0f} TL'ye çıkarmanı öneriyoruz."
        )
    else:
        action_label = "FİYAT İNDİRİMİ"
        action_desc = (
            f"Ürünün günlük satış hızı düşük ({velocity_30d:.1f} adet/gün), "
            f"stok seviyesi yüksek ({stock_quantity} adet). "
            f"Fiyatı %{abs(change_pct):.1f} indirerek {suggested_price_tl:,.0f} TL'ye düşürmeni öneriyoruz."
        )

    user_content = (
        f"Ürün: {product_name}\n"
        f"Öneri Türü: {action_label}\n"
        f"Mevcut Fiyat: {current_price_tl:,.2f} TL\n"
        f"Önerilen Fiyat: {suggested_price_tl:,.2f} TL\n"
        f"Değişim: %{change_pct:+.1f}\n"
        f"30 Günlük Satış Hızı: {velocity_30d:.1f} adet/gün\n"
        f"Mevcut Stok: {stock_quantity} adet\n"
        f"Beklenen Aylık Gelir Değişimi: {expected_delta_tl:+,.0f} TL\n"
        f"\n"
        f"{action_desc}\n"
        f"\n"
        f"Aşağıdaki 3 bölümü Türkçe yaz:\n"
        f"\n"
        f"## DURUM\n"
        f"Bu ürünün mevcut piyasa durumunu ve satış performansını kısaca anlat (2-3 cümle).\n"
        f"\n"
        f"## STRATEJİ\n"
        f"Önerilen fiyat değişikliğini neden yapmalıyız? "
        f"Bu strateji nasıl uygulanmalı? Somut adımlar ver (3-4 cümle).\n"
        f"\n"
        f"## RİSK\n"
        f"Bu fiyat değişikliğinin olası riskleri nelerdir ve nasıl yönetilmeli? (2-3 cümle)\n"
        f"\n"
        f"ÜSLUP: Önerilerin birer değerlendirmedir; nihai karar işletme sahibine aittir. "
        f"Kesin direktif değil, gerekçeli ve seçenekli bir dil kullan "
        f"(\"X yapmalısınız\" yerine \"X düşünebilirsiniz, çünkü ...\").\n"
        f"\n"
        f"DİL KURALI: Yalnızca Türkçe yaz. Jargon kullanma, esnafın anlayacağı sade bir dil kullan."
    )

    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_content},
    ]
