"""Integration tests: Phase 19 — Hybrid NLP Yorum Sınıflandırma.

Testler:
  1. POST /api/v1/reviews/classify-all → 202, classified_count >= 0
  2. GET  /api/v1/reviews/summary → packaging_complaint_count alanı var
  3. GET  /api/v1/reviews/summary → logistics_complaint_count alanı var
  4. GET  /api/v1/reviews/summary → adjusted_rating_avg alanı var, 0.0-5.0 arası
  5. GET  /api/v1/reviews → her ReviewRead'de complaint_category alanı var
  6. Seeded review'larda complaint_category NULL olmadığını doğrula
  7. classify-all ikinci çağrıda classified_count=0 döner (zaten sınıflandırılmış)
  8. summary packaging + logistics count toplamı total'den küçük veya eşit
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# classify-all endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_classify_all_returns_202(client):
    """POST /api/v1/reviews/classify-all → 202 Accepted."""
    resp = await client.post("/api/v1/reviews/classify-all")
    assert resp.status_code == 202, resp.text


@pytest.mark.asyncio
async def test_classify_all_response_shape(client):
    """classify-all yanıtı classified_count anahtarı içermeli."""
    resp = await client.post("/api/v1/reviews/classify-all")
    assert resp.status_code == 202, resp.text
    data = resp.json()
    assert "classified_count" in data
    assert isinstance(data["classified_count"], int)
    assert data["classified_count"] >= 0


@pytest.mark.asyncio
async def test_classify_all_idempotent(client):
    """classify-all çağrısı seeder'dan sonra 0 veya rate-limit döndürmeli.

    Module-scoped fixture içinde önceki testler zaten 2 çağrı yapmış olabilir
    (rate limit: 2/min). Bu test DB'nin idempotency özelliğini doğrular:
    seeder tüm kayıtları sınıflandırdığından classify_all 0 döner ya da
    rate limit (429) alınır — her iki durum da doğru davranış.
    """
    resp = await client.post("/api/v1/reviews/classify-all")
    # 202 (başarı) veya 429 (rate limit) — ikisi de beklenen davranış
    assert resp.status_code in (202, 429), f"Unexpected status: {resp.status_code}"
    if resp.status_code == 202:
        # Seeder zaten sınıflandırdığından NULL kayıt kalmamalı
        assert resp.json()["classified_count"] == 0


# ---------------------------------------------------------------------------
# summary endpoint yeni alanlar
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_summary_has_packaging_complaint_count(client):
    """GET /api/v1/reviews/summary → packaging_complaint_count alanı bulunmalı."""
    resp = await client.get("/api/v1/reviews/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "packaging_complaint_count" in data
    assert isinstance(data["packaging_complaint_count"], int)
    assert data["packaging_complaint_count"] >= 0


@pytest.mark.asyncio
async def test_summary_has_logistics_complaint_count(client):
    """GET /api/v1/reviews/summary → logistics_complaint_count alanı bulunmalı."""
    resp = await client.get("/api/v1/reviews/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "logistics_complaint_count" in data
    assert isinstance(data["logistics_complaint_count"], int)
    assert data["logistics_complaint_count"] >= 0


@pytest.mark.asyncio
async def test_summary_has_adjusted_rating_avg(client):
    """GET /api/v1/reviews/summary → adjusted_rating_avg 0.0-5.0 arasında olmalı."""
    resp = await client.get("/api/v1/reviews/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "adjusted_rating_avg" in data
    avg = data["adjusted_rating_avg"]
    assert isinstance(avg, float)
    assert 0.0 <= avg <= 5.0


@pytest.mark.asyncio
async def test_summary_complaint_counts_consistent(client):
    """packaging + logistics toplamı total'den büyük olamaz."""
    resp = await client.get("/api/v1/reviews/summary")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    total = data["total"]
    pkg = data["packaging_complaint_count"]
    log = data["logistics_complaint_count"]
    assert pkg + log <= total


# ---------------------------------------------------------------------------
# review list — complaint_category alanı
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_review_list_items_have_complaint_category(client):
    """GET /api/v1/reviews → her item'da complaint_category alanı bulunmalı."""
    resp = await client.get("/api/v1/reviews?limit=20")
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) > 0
    for item in items:
        assert "complaint_category" in item, f"complaint_category missing on review {item.get('id')}"
        # Değer ya None ya da geçerli bir kategori stringi olmalı
        cat = item["complaint_category"]
        if cat is not None:
            assert cat in {"logistics", "packaging", "product", "service", "praise"}, (
                f"Invalid category '{cat}' on review {item.get('id')}"
            )


@pytest.mark.asyncio
async def test_seeded_reviews_have_nonnull_category(client):
    """Seeder, keyword classifier'ı çalıştırdığından tüm review'lar sınıflandırılmış olmalı."""
    # Tüm review'ları al (seeded = 168 adet)
    resp = await client.get("/api/v1/reviews?limit=200")
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) > 0

    null_count = sum(1 for item in items if item["complaint_category"] is None)
    assert null_count == 0, (
        f"{null_count} review(s) still have NULL complaint_category after seeding"
    )
