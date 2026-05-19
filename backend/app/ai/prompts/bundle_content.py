"""Bundle içerik üretim prompt'u (Phase 18 — Akıllı Bundle Motoru).

Sistem: "Sen bir e-ticaret pazarlama metni yazarısın. Türkçe, kısa ve etkili yaz."
Çıktı formatı:
  ## PAKET ADI  (max 5 kelime)
  ## AÇIKLAMA   (max 2 cümle, neden birlikte almalı)
"""

from __future__ import annotations

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "bundle-content"
TEMPLATE_VERSION = "2026-05-15"

DEFAULT_MAX_TOKENS = 400
DEFAULT_TEMPERATURE = 0.6

_SYSTEM_MESSAGE = (
    USLUP_GUARD + "\n\n"
    "Sen bir e-ticaret pazarlama metni yazarısın. Türkçe, kısa ve etkili yaz."
)


def build_prompt(
    product_names: list[str],
    avg_bundle_value_cents: int,
    suggested_discount_pct: int,
) -> list[dict]:
    """Build the messages list for bundle name + description generation.

    Returns a list with system and user roles ready for Groq chat completions.
    """
    names_block = ", ".join(product_names)
    avg_bundle_tl = avg_bundle_value_cents / 100.0

    user_message = (
        f"Aşağıdaki ürünleri içeren bir paket için pazarlama içeriği yaz.\n"
        f"Ürünler: {names_block}\n"
        f"Paket ortalama değeri: {avg_bundle_tl:,.0f} TL\n"
        f"Önerilen indirim: %{suggested_discount_pct}\n"
        "\n"
        "ÇIKTI FORMATI — tam olarak şu iki bölümü yaz, başka şey ekleme:\n"
        "## PAKET ADI\n"
        "<maksimum 5 kelimelik çarpıcı paket adı>\n"
        "\n"
        "## AÇIKLAMA\n"
        "<neden birlikte alınmalı, maksimum 2 cümle>\n"
        "\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma."
    )

    return [
        {"role": "system", "content": _SYSTEM_MESSAGE},
        {"role": "user", "content": user_message},
    ]
