"""Unit tests: hybrid review classifier.

12 test:
  - classify_review_keyword: logistics, packaging, service, praise pattern'leri yakalıyor
  - classify_review_keyword: bilinmeyen yorum → None
  - classify_review_keyword: case-insensitive
  - classify_review_keyword: öncelik sırası (logistics önce gelir)
  - classify_review_ai: geçerli yanıt → doğru kategori
  - classify_review_ai: kısmi eşleşme → doğru kategori
  - classify_review_ai: geçersiz yanıt → "product" fallback
  - classify_review_ai: exception → "product" fallback
  - classify_review_hybrid: keyword eşleşmesi → AI çağrılmaz
  - classify_review_hybrid: keyword yok → AI fallback çağrılır
  - classify_review_hybrid: boş body → "product" döner (keyword None + AI safe fallback)
  - classify_review_ai: model doğru isimle çağrılıyor
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.services.review_classifier import (
    KEYWORD_RULES,
    classify_review_ai,
    classify_review_hybrid,
    classify_review_keyword,
)


# ---------------------------------------------------------------------------
# classify_review_keyword
# ---------------------------------------------------------------------------


def test_keyword_logistics_kargo():
    """'kargo' kelimesi logistics kategorisini yakalamalı."""
    assert classify_review_keyword("Kargo çok geç geldi.") == "logistics"


def test_keyword_logistics_gecikme():
    """'gecikti' kelimesi logistics regex'ini yakalamalı."""
    assert classify_review_keyword("Siparişim gecikti, hâlâ gelmedi.") == "logistics"


def test_keyword_packaging_kirik():
    """'kırık' kelimesi packaging kategorisini yakalamalı."""
    assert classify_review_keyword("Ürün kırık geldi, kutu hasarlıydı.") == "packaging"


def test_keyword_packaging_ambalaj():
    """'ambalaj' kelimesi packaging kategorisini yakalamalı."""
    assert classify_review_keyword("Ambalaj yetersizdi, ürün zarar görmüş.") == "packaging"


def test_keyword_service_iade():
    """'iade' kelimesi service kategorisini yakalamalı."""
    assert classify_review_keyword("iade islemim cozulmedi.") == "service"


def test_keyword_service_musteri_hizmetleri():
    """'müşteri hizmetleri' kelimesi service kategorisini yakalamalı."""
    assert classify_review_keyword("Müşteri hizmetleri hiç dönüş yapmadı.") == "service"


def test_keyword_praise_harika():
    """'harika' kelimesi praise kategorisini yakalamalı."""
    assert classify_review_keyword("Ürün harika, çok memnun kaldım!") == "praise"


def test_keyword_praise_tesekkur():
    """'teşekkür' kelimesi praise kategorisini yakalamalı."""
    assert classify_review_keyword("Teşekkür ederim, süper bir ürün.") == "praise"


def test_keyword_unknown_returns_none():
    """Hiçbir kural uymayan yorum için None dönmeli."""
    assert classify_review_keyword("Ürün kaliteli ve kullanışlı.") is None


def test_keyword_case_insensitive():
    """Büyük/küçük harf farkı gözetilmemeli."""
    assert classify_review_keyword("KARGO GECIKTI") == "logistics"
    assert classify_review_keyword("Harika Ürün") == "praise"


def test_keyword_empty_string_returns_none():
    """Boş string için None dönmeli."""
    assert classify_review_keyword("") is None


def test_keyword_rules_dict_has_all_expected_categories():
    """KEYWORD_RULES logistics, packaging, service, praise içermeli."""
    assert "logistics" in KEYWORD_RULES
    assert "packaging" in KEYWORD_RULES
    assert "service" in KEYWORD_RULES
    assert "praise" in KEYWORD_RULES
    # product keyword yok — AI ile çözülür
    assert "product" not in KEYWORD_RULES


# ---------------------------------------------------------------------------
# classify_review_ai
# ---------------------------------------------------------------------------


def _make_groq_response(content: str) -> MagicMock:
    """Sahte bir Groq chat completion response nesnesi döndür."""
    msg = MagicMock()
    msg.content = content
    choice = MagicMock()
    choice.message = msg
    resp = MagicMock()
    resp.choices = [choice]
    return resp


@pytest.mark.asyncio
async def test_ai_valid_response_logistics():
    """Groq 'logistics' döndürürse doğrudan kullanılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(return_value=_make_groq_response("logistics"))
    result = await classify_review_ai("teslimat gecikti", client)
    assert result == "logistics"


@pytest.mark.asyncio
async def test_ai_valid_response_praise():
    """Groq 'praise' döndürürse doğrudan kullanılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(return_value=_make_groq_response("praise"))
    result = await classify_review_ai("harika ürün", client)
    assert result == "praise"


@pytest.mark.asyncio
async def test_ai_partial_match_fallback():
    """Groq 'logistics category' gibi kısmi eşleşme döndürürse kategori çıkarılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(
        return_value=_make_groq_response("The category is: logistics")
    )
    result = await classify_review_ai("teslimat geç kaldı", client)
    assert result == "logistics"


@pytest.mark.asyncio
async def test_ai_invalid_response_returns_product():
    """Groq geçersiz yanıt döndürürse 'product' fallback kullanılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(
        return_value=_make_groq_response("Ben bir kategori belirleyemedim.")
    )
    result = await classify_review_ai("muğlak bir yorum", client)
    assert result == "product"


@pytest.mark.asyncio
async def test_ai_exception_returns_product():
    """Groq API exception atarsa 'product' fallback kullanılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(side_effect=RuntimeError("connection error"))
    result = await classify_review_ai("herhangi bir yorum", client)
    assert result == "product"


@pytest.mark.asyncio
async def test_ai_called_with_correct_model():
    """classify_review_ai doğru model adıyla Groq'u çağırmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(return_value=_make_groq_response("product"))
    await classify_review_ai("ürün kaliteli", client)
    call_kwargs = client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "llama-3.3-70b-versatile"
    assert call_kwargs["max_tokens"] == 20
    assert call_kwargs["temperature"] == 0.2


# ---------------------------------------------------------------------------
# classify_review_hybrid
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_hybrid_keyword_hit_no_ai_call():
    """Keyword eşleşmesi varsa AI çağrılmamalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock()
    result = await classify_review_hybrid("Kargo çok geç geldi.", client)
    assert result == "logistics"
    client.chat.completions.create.assert_not_called()


@pytest.mark.asyncio
async def test_hybrid_no_keyword_calls_ai():
    """Keyword eşleşmesi yoksa AI fallback çağrılmalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(return_value=_make_groq_response("product"))
    result = await classify_review_hybrid("Ürün beklentimi karşıladı.", client)
    assert result == "product"
    client.chat.completions.create.assert_called_once()


@pytest.mark.asyncio
async def test_hybrid_empty_body_returns_product():
    """Boş body için keyword None döner, AI fallback 'product' verir."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(return_value=_make_groq_response("product"))
    result = await classify_review_hybrid("", client)
    assert result == "product"


@pytest.mark.asyncio
async def test_hybrid_packaging_keyword_priority():
    """'kırık' kelimesi packaging kategorisini dönmeli, AI çağrılmamalı."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock()
    result = await classify_review_hybrid("Ürün kırık geldi.", client)
    assert result == "packaging"
    client.chat.completions.create.assert_not_called()


@pytest.mark.asyncio
async def test_hybrid_ai_error_still_returns_category():
    """AI hata atsa bile hybrid fonksiyon geçerli bir kategori dönmeli."""
    client = AsyncMock()
    client.chat.completions.create = AsyncMock(side_effect=Exception("upstream down"))
    result = await classify_review_hybrid("Ürün gayet iyiydi.", client)
    assert result in {"logistics", "packaging", "product", "service", "praise"}
