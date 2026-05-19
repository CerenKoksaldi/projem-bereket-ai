"""Finansal aksiyon planı prompt'u.

Ported from C:\\Users\\ceren\\BereketAI\\llm_service.py — function
``finansal_aksiyon_taslagi_ai`` (line 314).
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "finans-aksiyon"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 800
DEFAULT_TEMPERATURE = 0.5


def build_prompt(
    *,
    period_label: str,
    net_revenue_tl: float,
    gross_profit_tl: float,
    profit_margin: float,
    return_rate: float,
    avg_basket_tl: float,
    order_count: int,
    idle_capital_cents: int = 0,
) -> str:
    margin_pct = profit_margin * 100.0
    idle_capital_tl = idle_capital_cents / 100.0

    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Finansal Strateji Uzmanısın.\n"
        "Türk e-ticaret KOBİ'si için gerçekçi, uygulanabilir finansal aksiyon planları yazıyorsun.\n"
        "\n"
        f"DÖNEM: {period_label}\n"
        f"Net Ciro: {net_revenue_tl:,.0f} TL\n"
        f"Brüt Kâr: {gross_profit_tl:,.0f} TL\n"
        f"Kâr Marjı: %{margin_pct:.1f}\n"
        f"Sipariş Sayısı: {order_count}\n"
        f"Ortalama Sepet: {avg_basket_tl:,.0f} TL\n"
        f"İade Oranı: %{return_rate:.1f}\n"
        f"Atıl stok sermayesi: {idle_capital_tl:,.0f} TL\n"
        "\n"
        "GÖREV: 3 bölümlük aksiyon planı yaz.\n"
        "1. KISA VADELİ (1 hafta): Bu hafta yapılabilecek 2 somut adım. "
        "Nakit akışı veya iade yönetimi odaklı.\n"
        "2. ORTA VADELİ (1 ay): Önümüzdeki ay için marj veya sepet "
        "büyütme odaklı 2 öneri.\n"
        "3. RİSK UYARISI: Yukarıdaki metriklere göre dikkat edilmesi gereken "
        "1 risk başlığı ve onu nasıl azaltacağını söyle.\n"
        "\n"
        "Türkçe yaz, esnafın anlayacağı dilde — kafa karıştırıcı finans jargonu kullanma.\n"
        "\n"
        "ÜSLUP: Önerilerin birer değerlendirmedir; nihai karar işletme sahibine aittir. "
        "Kesin direktif değil, gerekçeli ve seçenekli bir dil kullan "
        "(\"X yapmalısınız\" yerine \"X düşünebilirsiniz, çünkü ...\").\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
