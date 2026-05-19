"""Öngörü Merkezi özet brief prompt'u.

Generates a Turkish-language AI brief covering all four forecast modules:
stockout risk, customer churn, cash flow projection, and demand trends.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "ongoru-brief"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 900
DEFAULT_TEMPERATURE = 0.4


def build_prompt(
    *,
    top_stockout: list[dict],   # [{name, days_until_stockout, current_stock}]
    top_churn: list[dict],       # [{customer_email, days_since_last, total_spent_tl}]
    cashflow_summary: dict,      # {end_balance_tl, days_to_danger, total_in_tl, total_out_tl}
    period_label: str = "Önümüzdeki 30 gün",
) -> str:
    # Build stockout section data
    stockout_lines: list[str] = []
    for item in top_stockout[:3]:
        name = item.get("name", "Bilinmeyen Ürün")
        days = item.get("days_until_stockout")
        stock = item.get("current_stock", 0)
        if days is not None:
            stockout_lines.append(f"  - {name}: {stock} adet kaldı, tahminen {days:.1f} günde tükenir")
        else:
            stockout_lines.append(f"  - {name}: {stock} adet kaldı, satış hareketi yok")
    stockout_text = "\n".join(stockout_lines) if stockout_lines else "  - Kritik stok riski tespit edilmedi"

    # Build churn section data
    churn_lines: list[str] = []
    for item in top_churn[:3]:
        email = item.get("customer_email", "müşteri")
        days = item.get("days_since_last", 0)
        spent = item.get("total_spent_tl", 0)
        churn_lines.append(f"  - {email}: {days} gündür alışveriş yapmadı, toplam harcama {spent:,.0f} TL")
    churn_text = "\n".join(churn_lines) if churn_lines else "  - Yüksek riskli müşteri tespit edilmedi"

    # Build cashflow section data
    end_balance = cashflow_summary.get("end_balance_tl", 0)
    days_to_danger = cashflow_summary.get("days_to_danger")
    total_in = cashflow_summary.get("total_in_tl", 0)
    total_out = cashflow_summary.get("total_out_tl", 0)

    if days_to_danger is not None:
        cashflow_danger_text = f"TEHLİKE: {days_to_danger} gün içinde nakit dengesi kritik seviyeye düşebilir."
    else:
        cashflow_danger_text = "60 günlük projeksiyonda kritik nakit riski görünmüyor."

    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Öngörü ve Planlama Uzmanısın.\n"
        "Türk e-ticaret KOBİ'si için veriye dayalı, pratik öngörü briefinleri yazıyorsun.\n"
        "\n"
        f"DÖNEM: {period_label}\n"
        "\n"
        "=== VERİ ÖZETİ ===\n"
        "\n"
        "STOK RİSKİ (En kritik ürünler):\n"
        f"{stockout_text}\n"
        "\n"
        "MÜŞTERİ KAYIP RİSKİ (En yüksek riskli müşteriler):\n"
        f"{churn_text}\n"
        "\n"
        "NAKİT AKIŞI (60 günlük projeksiyon):\n"
        f"  - Toplam giriş: {total_in:,.0f} TL\n"
        f"  - Toplam çıkış: {total_out:,.0f} TL\n"
        f"  - Dönem sonu bakiye: {end_balance:,.0f} TL\n"
        f"  - {cashflow_danger_text}\n"
        "\n"
        "=== GÖREV ===\n"
        "Yukarıdaki verilere dayanarak şu 4 bölümden oluşan bir özet brief yaz:\n"
        "\n"
        "1. **STOK UYARISI**\n"
        "En kritik 3 ürün için 1-2 cümlelik uyarı. En kritik ürün önce gelsin.\n"
        "\n"
        "2. **MÜŞTERİ TUTMA**\n"
        "En yüksek riskli 2-3 müşteri için: neden değerliler ve ne yapılmalı?\n"
        "\n"
        "3. **NAKİT SAĞLIĞI**\n"
        "60 günlük nakit projeksiyon özetini ver. Tehlike varsa ne zaman ve nasıl önlenir?\n"
        "\n"
        "4. **ÖNCELİK**\n"
        "Bu hafta yapılması gereken EN önemli tek iş — tek cümle, net ve eyleme geçirilebilir.\n"
        "\n"
        "ÜSLUP: Önerilerin birer değerlendirmedir; nihai karar işletme sahibine aittir. "
        "Kesin direktif değil, gerekçeli ve seçenekli bir dil kullan "
        "(\"X yapmalısınız\" yerine \"X düşünebilirsiniz, çünkü ...\").\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma. "
        "Esnafın anlayacağı sade bir dil kullan, finans veya teknik jargon kullanma."
    )
