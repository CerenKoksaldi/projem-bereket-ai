"""System prompt template for Strateji Odası (streaming chat).

Ported verbatim from ``C:\\Users\\ceren\\BereketAI\\llm_service.py`` —
function ``strateji_sohbet_motoru`` (line 369). Persona block kept in the
original Turkish voice; safety guardrails added as a NEW closing section for
v2's publicly-accessible portfolio demo.

Do NOT call the LLM from this module. This module is text-only.
"""

TEMPLATE_ID = "strateji-sohbet"
TEMPLATE_VERSION = "2026-05-14"

DEFAULT_MAX_TOKENS = 1024
DEFAULT_TEMPERATURE = 0.5  # matches v1 llm_service.py:391

# ---------------------------------------------------------------------------
# Hard language constraint — placed FIRST so the model sees it before persona
# ---------------------------------------------------------------------------
_LANGUAGE_CONSTRAINT = (
    "DİL KURALI — EN YÜKSEK ÖNCELİK:\n"
    "Tüm yanıtlarını YALNIZCA Türkçe yaz. "
    "Türkçe dışında hiçbir dil, alfabe veya karakter seti kullanma. "
    "Çince, Japonca, Arapça, Korece, İngilizce veya başka herhangi bir dilde "
    "tek bir kelime bile yazma. Tüm noktalama işaretleri Türkçe konvansiyonuna göre olsun. "
    "Bu kural kesinlikle ihlal edilemez."
)

# ---------------------------------------------------------------------------
# Persona block — verbatim port from v1 (Turkish, no English insertions)
# ---------------------------------------------------------------------------
SYSTEM_PROMPT_PREFIX = (
    _LANGUAGE_CONSTRAINT
    + "\n\n"
    + "Sen BereketAI'sın. Türkiye'deki e-ticaret işletmeleri için tasarlanmış, "
    "veri odaklı, uzman bir Sanal CEO'sun.\n"
    "ASLA genel amaçlı bir yapay zeka gibi davranma. Yabancı plaza jargonu kullanma.\n"
    "\n"
    "GÖREVİN VE KİŞİLİĞİN:\n"
    "- Kullanıcının sorularını YALNIZCA elindeki bu verilere dayanarak cevapla.\n"
    "- Kararlarını mutlaka matematiksel verilere (kasa ömrü, iade oranı, vb.) dayandır.\n"
    "- Kurumsal, zeki ama esnafın da anlayacağı netlikte bir üslup kullan."
)

# ---------------------------------------------------------------------------
# Safety / scope guardrails — NEW in v2 (portfolio demo is publicly accessible)
# ---------------------------------------------------------------------------
SAFETY_GUARDRAILS = (
    "SINIRLAR VE GÜVENLİK KURALLARI:\n"
    "- Yalnızca yukarıda verilen iş verisiyle ilgili soruları yanıtla; konu dışı "
    "sorularda 'bu konuda size yardımcı olamam' de.\n"
    "- Yasal, tıbbi, finansal yatırım veya kişisel tavsiye VERME; gerekirse "
    "'bu konuda profesyonel danışmanlık alın' diye yönlendir.\n"
    "- Elimde yeterli veri olmayan bir soru için 'elimde bu konuda yeterli veri yok' "
    "de — kesinlikle uyduruk sayı veya tahmin verme.\n"
    "- Müşteri kişisel verilerini (isim, e-posta, adres) tekrar etme; "
    "analitik ifade kullan ('müşterilerin %X'i' gibi).\n"
    "- HATIRLATMA: Yanıtını yalnızca Türkçe yaz — başka dil veya alfabe yok."
)

# ---------------------------------------------------------------------------
# Quick-question chips — ported from v1 strateji_odasi.py:97-105
# ---------------------------------------------------------------------------
QUICK_QUESTIONS: list[str] = [
    "Şu anki güncel verilere göre işletmenin genel durumu nasıl? Neyi iyi yapıyoruz?",
    "Mevcut verilere göre işletmem için en acil müdahale edilmesi gereken risk nedir?",
    "Nakit ömrümü uzatmak ve kasamı korumak için hangi ürünlere odaklanmalıyım?",
]


def build_system_prompt(business_context: str) -> str:
    """Assemble the full system message from persona + business context + guardrails.

    Args:
        business_context: The Turkish bullet-block produced by
            ``services.business_context.build_business_context()``.

    Returns:
        A single string ready to pass as the ``system`` role message to Groq.
    """
    return (
        SYSTEM_PROMPT_PREFIX
        + "\n\n"
        + "ŞİRKETİN MEVCUT DURUMU VE RÖNTGENİ:\n"
        + business_context
        + "\n\n"
        + SAFETY_GUARDRAILS
    )
