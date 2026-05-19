"""Hybrid review sınıflandırma servisi.

Önce keyword regex'lere bak; eşleşme yoksa Groq AI fallback.
Seed sırasında sadece keyword classifier çağrılır — AI token harcanmaz.
"""

from __future__ import annotations

import re
from typing import Any

import structlog

log = structlog.get_logger()

# ---------------------------------------------------------------------------
# Keyword kuralları
# ---------------------------------------------------------------------------

KEYWORD_RULES: dict[str, list[str]] = {
    "logistics": [
        r"\bkargo\b",
        r"\bteslimat\b",
        r"\bgecik\w*",
        r"\bkurye\b",
        r"\byurtdışı\b",
        r"\byurt\s*içi\b",
        r"\baras\b",
        r"\bptt\b",
        r"\bhepsijet\b",
        r"\bsürat\b",
        r"\bgelme\w*",
        r"\bbekled\w*",
        r"\bgeç\b",
        r"\bgelmedi\b",
        r"\byolda\b",
    ],
    "packaging": [
        r"\bkırık\b",
        r"\bkırılmış\b",
        r"\bçatlak\b",
        r"\bzararlı\b",
        r"\bambalaj\b",
        r"\bpaketleme\b",
        r"\bbubble\b",
        r"\bdokülmüş\b",
        r"\bçizik\b",
        r"\beyiştirilmiş\b",
        r"\bhasarlı\b",
        r"\bzedeli\b",
    ],
    "service": [
        r"\bmüşteri\s+hizmet\w*",
        r"\biade\b",
        r"\bgeri\s+ödeme\b",
        r"\biletişim\b",
        r"\bdönüş\b",
        r"\bcevap\s+vermedi\b",
    ],
    "praise": [
        r"\bharika\b",
        r"\bmükemmel\b",
        r"\bçok\s+beğend\w*",
        r"\btavsiye\b",
        r"\bsüper\b",
        r"\beşsiz\b",
        r"\bperfect\b",
        r"\bbravo\b",
        r"\bteşekkür\b",
        r"\bmaşallah\b",
    ],
}

# ---------------------------------------------------------------------------
# Keyword sınıflandırıcı (sync — seed'de kullanılır)
# ---------------------------------------------------------------------------


def classify_review_keyword(body: str) -> str | None:
    """Keyword regex eşleşmesine göre kategori döndür.

    İlk eşleşen kategorinin adını döndürür. Hiçbir kural uymuyorsa None.
    Case-insensitive.
    """
    lower = body.lower()
    for category, patterns in KEYWORD_RULES.items():
        for pattern in patterns:
            if re.search(pattern, lower):
                return category
    return None


# ---------------------------------------------------------------------------
# AI sınıflandırıcı (async — production endpoint'te kullanılır)
# ---------------------------------------------------------------------------


async def classify_review_ai(body: str, _unused: Any = None) -> str:
    """Gemini ile tek-token sınıflandırma.

    ``_unused`` argümanı geriye dönük uyumluluk için tutulur (önceden
    Groq client geçiliyordu); artık fonksiyon kendi Gemini modelini oluşturur.

    Hata olursa (bütçe aşımı, network, geçersiz yanıt) güvenli fallback
    olarak 'product' döndürür.
    """
    from app.ai.client import get_groq_client  # noqa: PLC0415
    from app.ai.prompts.yorum_siniflandir import (  # noqa: PLC0415
        DEFAULT_MAX_TOKENS,
        DEFAULT_TEMPERATURE,
        VALID_CATEGORIES,
        build_prompt,
    )
    from app.config import get_settings  # noqa: PLC0415

    try:
        messages = build_prompt(body)
        client = get_groq_client()

        response = await client.chat.completions.create(
            model=get_settings().groq_model,
            messages=messages,
            max_tokens=DEFAULT_MAX_TOKENS,
            temperature=DEFAULT_TEMPERATURE,
        )
        result = (response.choices[0].message.content or "").strip().lower()

        if result in VALID_CATEGORIES:
            return result

        # Kısmi eşleşme: model "logistics category" gibi bir şey döndürdüyse
        for cat in VALID_CATEGORIES:
            if cat in result:
                return cat

        log.warning(
            "review_classifier.ai_invalid_response",
            result=result,
            fallback="product",
        )
        return "product"

    except Exception as exc:  # noqa: BLE001
        log.warning(
            "review_classifier.ai_error",
            error=str(exc),
            fallback="product",
        )
        return "product"


# ---------------------------------------------------------------------------
# Hybrid sınıflandırıcı (async — production endpoint'te kullanılır)
# ---------------------------------------------------------------------------


async def classify_review_hybrid(body: str, model: Any) -> str:
    """Hybrid: önce keyword, belirsizse AI fallback.

    Her durumda geçerli bir kategori stringi döndürür ('product' minimum).
    """
    keyword_result = classify_review_keyword(body)
    if keyword_result is not None:
        log.debug(
            "review_classifier.keyword_hit",
            category=keyword_result,
        )
        return keyword_result

    log.debug("review_classifier.ai_fallback")
    return await classify_review_ai(body, model)
