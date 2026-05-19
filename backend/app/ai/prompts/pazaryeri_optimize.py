"""Pazaryeri komisyon optimizasyon prompt'u.

Generates Turkish-language cross-platform marketplace optimization advice
for a single product across Trendyol, Hepsiburada, and N11.
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "pazaryeri-optimize"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 700
DEFAULT_TEMPERATURE = 0.4


def build_prompt(
    *,
    product_name: str,
    product_category: str,
    platforms: list[dict],
) -> str:
    """Build the optimization prompt for a product across marketplaces.

    Each dict in ``platforms`` must have:
        name, commission_rate, listing_price_cents, listing_stock,
        sale_count_30d, view_count_30d
    """
    lines: list[str] = [
        USLUP_GUARD,
        "",
        "Sen BereketAI'ın Pazaryeri Strateji Uzmanısın.",
        "Türk e-ticaret KOBİ'si için Trendyol, Hepsiburada ve N11 platformlarında",
        "somut, uygulanabilir komisyon ve listeleme optimizasyon tavsiyeleri üretiyorsun.",
        "",
        f"ÜRÜN: {product_name}",
        f"KATEGORİ: {product_category}",
        "",
        "PLATFORM VERİLERİ:",
    ]

    for p in platforms:
        price_tl = p.get("listing_price_cents", 0) / 100.0
        commission_pct = p.get("commission_rate", 0) * 100.0
        net_price_tl = price_tl * (1.0 - p.get("commission_rate", 0))
        lines.append(
            f"  - {p.get('name', 'Bilinmiyor')}: "
            f"Fiyat={price_tl:,.2f} TL, "
            f"Komisyon=%{commission_pct:.0f}, "
            f"Net Kazanç={net_price_tl:,.2f} TL/adet, "
            f"30 Günlük Satış={p.get('sale_count_30d', 0)}, "
            f"30 Günlük Görüntülenme={p.get('view_count_30d', 0)}, "
            f"Stok={p.get('listing_stock', 0)}"
        )

    lines += [
        "",
        "GÖREV: Tam olarak 3 bölüm içeren bir optimizasyon raporu yaz:",
        "",
        "1. ANALİZ",
        "   2 cümlede özetle: hangi platform en iyi performansı gösteriyor ve hangisi geride kalıyor?",
        "   Net kazanç, satış hacmi ve görüntülenme oranını dikkate al.",
        "",
        "2. ÖNERİ",
        "   2-3 madde halinde somut aksiyonlar ver:",
        "   - Hangi platformda fiyat değişikliği yapılmalı (ve ne kadar)?",
        "   - Stok nasıl yeniden dağıtılmalı?",
        "   - Düşük performanslı platform için paus/aktif etme kararı?",
        "",
        "3. BEKLENEN KAZANÇ",
        "   1 cümle: Bu öneriyi uygularsanız aylık tahmini +X TL kazanırsınız.",
        "   Gerçekçi ve somut bir rakam ver.",
        "",
        "ÜSLUP: Önerilerin birer değerlendirmedir; nihai karar işletme sahibine aittir.",
        "Kesin direktif değil, gerekçeli ve seçenekli bir dil kullan",
        "(\"X yapmalısınız\" yerine \"X düşünebilirsiniz, çünkü ...\").",
        "",
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma.",
    ]

    return "\n".join(lines)
