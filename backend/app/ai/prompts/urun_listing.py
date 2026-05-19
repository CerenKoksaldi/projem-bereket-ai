"""AI Ürün Listing Sihirbazı prompt'u.

Generates a Turkish SEO-friendly product listing (title, short description,
long description, SEO tags) from sector-agnostic product attributes.

Faz 2: Category-specific fields (scent, burn_time_hours, skin_type,
dimensions, etc.) are now passed via an `attributes` dict. A label map
translates known keys to Turkish display labels; unknown keys fall back to
the raw key — this keeps the prompt working for any new sector
(electronics, textile, …) without code changes.
"""

from __future__ import annotations

from typing import Any

from app.ai.prompts._uslup_guard import USLUP_GUARD

TEMPLATE_ID = "urun-listing"
TEMPLATE_VERSION = "2026-05-15"

DEFAULT_MAX_TOKENS = 900
DEFAULT_TEMPERATURE = 0.7

VALID_TONES = (
    "Lüks & Premium",
    "Samimi & İçten",
    "Eğlenceli",
    "Minimalist",
)

# Known attribute keys → Turkish labels for prompt display.
# Faz 3 will replace this hardcoded map with Category.schema_definition
# entries pulled from the database.
_ATTRIBUTE_LABELS: dict[str, str] = {
    "scent": "Koku",
    "burn_time_hours": "Yanma Süresi (saat)",
    "diameter_cm": "Çap (cm)",
    "height_cm": "Yükseklik (cm)",
    "dimensions": "Boyutlar",
    "skin_type": "Cilt Tipi",
    "box_contents": "Kutu İçeriği",
    "diffuser_lifetime_months": "Ömür (ay)",
    "ram_gb": "RAM (GB)",
    "ssd_gb": "SSD (GB)",
    "watt": "Güç (W)",
    "color": "Renk",
}


def _format_attribute(key: str, val: Any) -> list[str]:
    """Render one attribute entry as one or more "Label: value" lines.

    Handles nested dicts (e.g. {"dimensions": {"diameter_cm": 10}}) by
    flattening one level — the inner labels are looked up in the same map.
    """
    if val is None or val == "":
        return []
    label = _ATTRIBUTE_LABELS.get(key, key)
    if isinstance(val, dict):
        lines: list[str] = []
        for subkey, subval in val.items():
            if subval is None or subval == "":
                continue
            sublabel = _ATTRIBUTE_LABELS.get(subkey, subkey)
            lines.append(f"{sublabel}: {subval}")
        return lines
    return [f"{label}: {val}"]


def build_prompt(
    *,
    category: str,
    attributes: dict[str, Any] | None = None,
    materials: list[str] | None = None,
    weight_grams: int | None = None,
    is_vegan: bool = False,
    is_handmade: bool = False,
    target_audience: str | None = None,
    tone_of_voice: str = "Samimi & İçten",
    # Faz 3: DB-driven category guidance + sector context injection.
    # `category_guidance` comes from Category.guidance_text in the DB;
    # `business_name` and `sector` come from the active BusinessProfile.
    # All three default to safe empty strings so unit tests can call
    # build_prompt() with only `category` and still get a valid prompt.
    category_guidance: str | None = None,
    business_name: str | None = None,
    sector: str | None = None,
) -> str:
    """Build the user-turn prompt for listing generation.

    Returns a prompt that instructs the model to produce exactly four
    markdown-headed sections in Turkish, in the requested tone, with TAM 6
    comma-separated SEO tags.
    """
    attributes = attributes or {}
    materials = materials or []

    # ---- Build attribute block ----
    attrs: list[str] = [f"Kategori: {category}"]

    # Category-agnostic attribute keys flow through the label map.
    for key, val in attributes.items():
        attrs.extend(_format_attribute(key, val))

    if materials:
        attrs.append(f"Malzemeler: {', '.join(materials)}")
    if weight_grams is not None:
        attrs.append(f"Ağırlık: {weight_grams} gr")
    if is_vegan:
        attrs.append("Vegan: Evet")
    if is_handmade:
        attrs.append("El Yapımı: Evet")
    if target_audience:
        attrs.append(f"Hedef Kitle: {target_audience}")

    attrs_block = "\n".join(f"- {a}" for a in attrs)

    # ---- Category-specific guidance (Faz 3: DB-driven) ----
    category_guidance_block = ""
    if category_guidance:
        category_guidance_block = (
            f"\nKATEGORİ NOTU ({category}): {category_guidance}"
        )

    # ---- Sector / business context (vision doc madde 6: universal system prompt) ----
    sector_context_block = ""
    if business_name or sector:
        sector_context_block = (
            f"\nİŞLETME BAĞLAMI: {business_name or '—'}"
            f" ({sector or '—'} sektörü). Tüm metinleri bu işletmenin "
            "müşteri tabanı ve sektörel terminolojisine uygun yaz.\n"
        )

    # ---- Tone of voice ----
    tone = tone_of_voice if tone_of_voice in VALID_TONES else "Samimi & İçten"
    tone_block = (
        f"\nSES TONU: Tüm metinleri '{tone}' tonunda yaz.\n"
        "- Lüks & Premium → seçkin, sofistike kelimeler, ölçülü duygu, kalite vurgusu.\n"
        "- Samimi & İçten → sıcak, kişisel, içten dil, müşteriyle yakınlık kur.\n"
        "- Eğlenceli → enerjik, modern dil, kısa cümleler, hafif espri.\n"
        "- Minimalist → kısa, net, sıfat azlığı, fonksiyonel ve ölçülü.\n"
    )

    # ---- Target audience weaving ----
    audience_instruction = ""
    if target_audience:
        audience_instruction = (
            f"\nHEDEF KİTLE NOTU: Uzun açıklamada '{target_audience}' hedef kitlesine "
            "hitap eden bir dil ve bağlam kullan."
        )

    return (
        USLUP_GUARD + "\n\n"
        "Sen BereketAI'ın Ürün Listing Uzmanısın.\n"
        "Türk e-ticaret KOBİ'leri için Türkçe, SEO dostu, dönüşüm odaklı "
        "ürün listing metinleri yazıyorsun.\n"
        f"{sector_context_block}"
        "\n"
        "ÜRÜN ÖZELLİKLERİ:\n"
        f"{attrs_block}\n"
        f"{category_guidance_block}"
        f"{tone_block}"
        f"{audience_instruction}"
        "\n\n"
        "GÖREV: Aşağıdaki 4 bölümü SIRASIYLA ve AYNEN bu başlıklarla üret.\n"
        "\n"
        "## BAŞLIK\n"
        "[Türkçe, SEO-friendly, 50-70 karakter ürün başlığı. Tek satır.]\n"
        "\n"
        "## KISA AÇIKLAMA\n"
        "[80-120 karakter — pazaryeri listingi için. Tek paragraf.]\n"
        "\n"
        "## UZUN AÇIKLAMA\n"
        "[3-4 paragraf, 400-600 karakter. Hikaye anlatımı, malzeme/özellik vurgusu, "
        "duygusal bağlantı kurmaya çalış. Markdown kullanma — düz Türkçe.]\n"
        "\n"
        "## SEO ETİKETLERİ\n"
        "[TAM 6 etiket, SADECE virgülle ayrılmış, küçük harf, boşluk yerine tire. "
        "Başına numara veya madde işareti KOYMA. Tek satırda yaz.]\n"
        "Örnek format: el-yapımı-mum, doğal-soya-mumu, lavanta-mum, aromaterapi-mum, vegan-mum, hediye-mum\n"
        "\n"
        "ÇIKTI FORMATI: Yukarıdaki 4 başlığı KESİNLİKLE bu sırayla ve aynı şekilde kullan.\n"
        "DİL KURALI: Yalnızca Türkçe yaz. Başka dil, alfabe veya karakter seti kullanma.\n"
        "SEO ETİKETLERİ TAM 6 TANE olmalı, satır başlarında '-' '*' veya '1.' KULLANMA, "
        "sadece virgül ayraç. Aksi halde sistem etiketleri okuyamaz."
    )
