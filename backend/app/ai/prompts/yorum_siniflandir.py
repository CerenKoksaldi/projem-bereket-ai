"""Yorum sınıflandırma prompt.

Hybrid sınıflandırma sisteminin AI fallback katmanı. Keyword eşleşmesi
yoksa bu prompt Groq'a iletilir; tek kelime kategori adı döndürmesi beklenir.

Çıktı değerleri: logistics | packaging | product | service | praise
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "yorum-siniflandir"
TEMPLATE_VERSION = "2026-05-15"
DEFAULT_MAX_TOKENS = 20
DEFAULT_TEMPERATURE = 0.2

VALID_CATEGORIES = {"logistics", "packaging", "product", "service", "praise"}


def build_prompt(review_body: str) -> list[dict]:
    """Build the messages list for a single-token classification call."""
    system = (
        USLUP_GUARD + "\n\n"
        "Sen bir e-ticaret yorum sınıflandırma asistanısın. "
        "Sana verilen müşteri yorumunu analiz et ve aşağıdaki 5 kategoriden BİRİNİ döndür:\n"
        "- logistics: Kargo, teslimat, kurye ile ilgili şikayetler\n"
        "- packaging: Paket, ambalaj, kırık/çizik ürün (taşıma hasarı)\n"
        "- product: Ürünün kendisiyle ilgili (kalite, tasarım, fayda)\n"
        "- service: Müşteri hizmetleri, iade, iletişim\n"
        "- praise: Genel memnuniyet, olumlu yorum\n\n"
        "SADECE bu 5 kelimeden birini yaz. Başka hiçbir şey yazma."
    )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": f"Yorum: {review_body[:500]}"},
    ]
