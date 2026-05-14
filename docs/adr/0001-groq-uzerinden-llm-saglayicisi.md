# ADR-0001: LLM sağlayıcı olarak Groq seçilmesi

- **Status:** accepted
- **Date:** 2026-05-14
- **Deciders:** system-architect, ceren (proje sahibi)

## Context

BereketAI v1, Streamlit tabanlı orijinal prototip, Groq üzerinden
`llama-3.3-70b-versatile` modelini kullanıyordu. v2 yeniden yazımı için iki
seçenek vardı:

1. **Groq + Llama 3.3 70B** (v1 ile aynı).
2. **Anthropic + Claude Sonnet/Haiku** (v2 ajan ekibinin skill dosyalarının
   ilk taslakta önerdiği).

Proje hedefi production değil, portfolio/mülakat demosu. Tek geliştirici, sıfır
yatırım, kısa teslim takvimi (~4 hafta). Demo kamuya açık olacağı için
maliyet/rate-limit riski belirgin. LLM kullanımı üç prompt'tan ibaret:
streaming chat, Ana Panel özeti, rakip strateji önerisi — hepsi Türkçe.
Proje sahibinde sadece Groq API anahtarı var; Anthropic anahtarı yok.

## Decision

LLM sağlayıcısı olarak **Groq**, model olarak **`llama-3.3-70b-versatile`**
kullanılacak. Backend'de tek bir `app/ai/client.py` üzerinden `AsyncGroq`
istemcisi singleton olarak paylaşılır; tüm prompt portları (`strateji_sohbet`,
`ana_panel_summary`, `rakip_strateji`) bu istemciyi çağırır. Akış için
Groq SDK'nın `stream=True` desteği SSE wire formatına çevrilir.

## Consequences

- **Positive:**
  - v1 ile birebir aynı model → prompt taşıma riski sıfır (Türkçe ton, JSON
    uyumu, yanıt uzunluğu önceden doğrulanmış).
  - Ücretsiz katman demo trafiği için yeterli; kart bilgisi gerektirmiyor.
  - Groq çıkarım hızı (300+ token/sn) streaming demoda görsel olarak çarpıcı —
    portfolio için artı.
  - Proje sahibinin sadece Groq anahtarı var; ekstra hesap açma gereksiz.

- **Negative:**
  - Prompt caching desteği yok (Anthropic'in `cache_control: ephemeral`
    özelliğine eşdeğer bir mekanizma sunmuyor). İşletme bağlam bloğu her
    istekte yeniden gönderiliyor; demo ölçeğinde sorun değil ama production'da
    olurdu.
  - Tool use / function calling API'si Anthropic'in seviyesinde değil; ileride
    araç kullanımı gerekirse refactor gerekir.
  - Llama 3.3'ün Türkçe nüansı Claude'a göre biraz daha düşük; dil-karışım
    bug'ı (Çince karakter sızması) tek bir prod sorununda gözlendi ve sistem
    prompt'una `_LANGUAGE_CONSTRAINT` bloğu eklenerek azaltıldı.

- **Neutral:**
  - Tüm AI çağrıları FastAPI üzerinden geçiyor — sağlayıcı değiştirmek istenirse
    sadece `app/ai/client.py` ve `app/ai/prompts/*` modülleri etkilenir.
  - Skill dosyaları (`claude-api-integration.md`) silindi, yerine
    `groq-api-integration.md` yazıldı.

## Alternatives considered

- **Anthropic Claude Sonnet 4.6:** Türkçe çıktı kalitesi ve prompt caching daha
  iyi olurdu; reddedildi çünkü proje sahibinde anahtar yok, ücretsiz katman
  yok, demo için yatırım yapılmayacak.
- **OpenAI GPT-4o-mini:** Maliyet rekabetçi; reddedildi çünkü v1'den taşıma
  riski yaratırdı (yeni prompt mühendisliği gerekli) ve sağlayıcı çeşitlendirme
  bu demoda faydasız.
- **Yerel model (Ollama + Llama 3.3):** Sıfır API maliyeti; reddedildi çünkü
  demo Railway/Vercel'de canlı çalışacak — Railway free tier üzerinde 70B model
  çalıştırılamaz.

## References

- v1 implementasyonu: `C:\Users\ceren\BereketAI\llm_service.py` — `client.chat.completions.create(model="llama-3.3-70b-versatile")` çağrıları.
- Groq API docs: https://console.groq.com/docs/api-reference
- Dil-karışım bug'ı düzeltmesi: `backend/app/ai/prompts/strateji_sohbet.py` —
  `_LANGUAGE_CONSTRAINT` bloğu (2026-05-14).
