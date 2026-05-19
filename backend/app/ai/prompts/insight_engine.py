"""AI prompt template for the Bereket Insight Engine.

The Insight Engine fuses three signals — cash-flow risk, stockout risk,
and competitor price gap — into a single 2-sentence "Günün Stratejik
Çıkarımı" (Daily Strategic Insight). Unlike the legacy ana_panel_summary
which just narrates KPIs, this prompt asks the model to find a LOGICAL
LINK between the signals (e.g. "X is bloating cash while Y is running
out — discount X to free capital, restock Y to capture demand").

This module is text-only. Do NOT import the Groq client here.

The prompt is sent as a ``user`` message (not a ``system`` message) —
same pattern as ana_panel_summary for consistency.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "insight-engine"
TEMPLATE_VERSION = "2026-05-16"
DEFAULT_MAX_TOKENS = 350
DEFAULT_TEMPERATURE = 0.3


def build_prompt(
    cashflow_danger_date: str | None,
    cashflow_days_until_danger: int | None,
    top_stockout_product: str | None,
    top_stockout_severity: str | None,
    top_stockout_days: float | None,
    top_idle_product: str | None,
    top_idle_locked_tl: float | None,
    competitor_product_name: str | None,
    competitor_price_gap_pct: float | None,
) -> str:
    """Build the user-role prompt for the Bereket Insight Engine.

    Args:
        cashflow_danger_date: ISO date string of first cash-danger day, or None.
        cashflow_days_until_danger: How many days until cash hits danger zone.
        top_stockout_product: Name of the highest-severity stockout-risk product.
        top_stockout_severity: "yüksek" | "orta" | "düşük" — severity bucket.
        top_stockout_days: Days remaining until stockout (None if velocity=0).
        top_idle_product: Name of the slowest-moving product locking capital.
        top_idle_locked_tl: TL amount locked in the idle product.
        competitor_product_name: Name of the product compared against competitors.
        competitor_price_gap_pct: How much we're priced above/below competitors (%).

    Returns:
        A single string ready to pass as a ``user`` role message to Groq.
    """
    # Build cashflow signal line
    if cashflow_danger_date and cashflow_days_until_danger is not None:
        cashflow_line = (
            f"- Nakit Akışı: {cashflow_days_until_danger} gün sonra "
            f"({cashflow_danger_date}) tehlike eşiğine giriyor."
        )
    else:
        cashflow_line = "- Nakit Akışı: 14 gün içinde tehlike sinyali yok."

    # Build stockout signal line
    if top_stockout_product and top_stockout_severity:
        if top_stockout_days is not None:
            stockout_line = (
                f"- Stok Tükenme Riski: '{top_stockout_product}' ({top_stockout_severity}) "
                f"— yaklaşık {top_stockout_days:.0f} gün stok kaldı."
            )
        else:
            stockout_line = (
                f"- Stok Tükenme Riski: '{top_stockout_product}' ({top_stockout_severity})."
            )
    else:
        stockout_line = "- Stok Tükenme Riski: Şu an kritik ürün yok."

    # Build idle capital signal line
    if top_idle_product and top_idle_locked_tl is not None:
        idle_line = (
            f"- Şişen Stok: '{top_idle_product}' "
            f"— yaklaşık {top_idle_locked_tl:,.0f} TL sermaye kilitli, yavaş hareket ediyor."
        )
    else:
        idle_line = "- Şişen Stok: Kritik yavaş hareket eden ürün yok."

    # Build competitor signal line
    if competitor_product_name and competitor_price_gap_pct is not None:
        if competitor_price_gap_pct > 0:
            comp_line = (
                f"- Rakip Karşılaştırması: '{competitor_product_name}' rakiplere göre "
                f"%{competitor_price_gap_pct:.0f} daha pahalı."
            )
        elif competitor_price_gap_pct < 0:
            comp_line = (
                f"- Rakip Karşılaştırması: '{competitor_product_name}' rakiplere göre "
                f"%{abs(competitor_price_gap_pct):.0f} daha ucuz."
            )
        else:
            comp_line = (
                f"- Rakip Karşılaştırması: '{competitor_product_name}' rakiplerle aynı fiyatta."
            )
    else:
        comp_line = "- Rakip Karşılaştırması: Yeterli veri yok."

    return (
        USLUP_GUARD + "\n\n"
        "Sen 'BereketAI'sın. İşletme sahibine bugün için TEK BİR stratejik "
        "çıkarım sunacaksın. Aşağıda üç farklı modülden gelen sinyaller var; "
        "bu sinyaller arasında MANTIKSAL BİR BAĞ kurarak bütünsel bir aksiyon "
        "önerisi üret.\n"
        "\n"
        "BUGÜNÜN SİNYALLERİ:\n"
        f"{cashflow_line}\n"
        f"{stockout_line}\n"
        f"{idle_line}\n"
        f"{comp_line}\n"
        "\n"
        "GÖREV:\n"
        "1. Tam 2 cümle yaz — ne daha az, ne daha fazla.\n"
        "2. İlk cümlede iki sinyali bağla (örn. 'X şişerken Y tükeniyor' veya "
        "'Z pahalı kalmış, nakit yavaşlıyor').\n"
        "3. İkinci cümlede tek, somut, bugün uygulanabilir bir aksiyon öner.\n"
        "4. Selamlama yapma, jenerik tavsiye verme, sayıları aynen tekrar etme — "
        "anlam çıkar.\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )
