"""Integration tests for Phase 18 — Akıllı Bundle Motoru endpoints.

  GET  /api/v1/dashboard/bundle-recommendations
  POST /api/v1/dashboard/bundle-content

All tests use the module-scoped ``client`` fixture from conftest.py which
provides a seeded SQLite database. The bundle-content SSE endpoint requires
a live Groq key and is only smoke-tested for HTTP status and content-type;
the AI stream itself is not asserted.
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# GET /api/v1/dashboard/bundle-recommendations
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_bundle_recommendations_returns_200(client):
    """GET /bundle-recommendations → 200 OK."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_bundle_recommendations_schema(client):
    """Response must conform to BundleRecommendationList shape."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    body = resp.json()

    assert "items" in body
    assert "basket_pairs_found" in body
    assert "categorical_pairs_used" in body
    assert isinstance(body["items"], list)
    assert isinstance(body["basket_pairs_found"], int)
    assert isinstance(body["categorical_pairs_used"], int)


@pytest.mark.asyncio
async def test_bundle_recommendations_not_empty(client):
    """Seeded DB has products in multiple categories → at least one recommendation."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    body = resp.json()
    # We may get basket or categorical recommendations — at least one must be present
    assert len(body["items"]) >= 1


@pytest.mark.asyncio
async def test_bundle_recommendations_item_shape(client):
    """Each item must have the required fields with correct types."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    items = resp.json()["items"]

    for item in items:
        assert "products" in item
        assert "confidence" in item
        assert "source" in item
        assert "co_purchase_count" in item
        assert "avg_bundle_value_cents" in item
        assert "suggested_discount_pct" in item
        assert isinstance(item["products"], list)
        assert len(item["products"]) >= 2
        assert isinstance(item["confidence"], float)
        assert 0.0 <= item["confidence"] <= 1.0
        assert item["source"] in ("basket", "categorical")
        assert isinstance(item["co_purchase_count"], int)
        assert isinstance(item["avg_bundle_value_cents"], int)
        assert isinstance(item["suggested_discount_pct"], int)


@pytest.mark.asyncio
async def test_bundle_recommendations_source_values(client):
    """source field must be either 'basket' or 'categorical'."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["source"] in ("basket", "categorical")


@pytest.mark.asyncio
async def test_bundle_recommendations_limit_param(client):
    """?limit=2 must return at most 2 items."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations?limit=2")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) <= 2


@pytest.mark.asyncio
async def test_bundle_recommendations_limit_1(client):
    """?limit=1 must return at most 1 item."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations?limit=1")
    assert resp.status_code == 200
    assert len(resp.json()["items"]) <= 1


@pytest.mark.asyncio
async def test_bundle_recommendations_product_summary_shape(client):
    """Each product in a bundle must have id, name, price_cents, category."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        for product in item["products"]:
            assert "id" in product
            assert "name" in product
            assert "price_cents" in product
            assert "category" in product
            assert isinstance(product["id"], int)
            assert isinstance(product["name"], str)
            assert isinstance(product["price_cents"], int)


@pytest.mark.asyncio
async def test_bundle_recommendations_discount_range(client):
    """suggested_discount_pct must be 8, 12, or 15."""
    resp = await client.get("/api/v1/dashboard/bundle-recommendations")
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert item["suggested_discount_pct"] in (8, 12, 15)


# ---------------------------------------------------------------------------
# POST /api/v1/dashboard/bundle-content (SSE)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_bundle_content_with_valid_ids_returns_streaming(client):
    """POST /bundle-content with valid product IDs returns text/event-stream or 200."""
    # Fetch real product IDs from the seeded DB
    products_resp = await client.get("/api/v1/products?limit=2")
    assert products_resp.status_code == 200
    items = products_resp.json()["items"]
    product_ids = [item["id"] for item in items[:2]]

    resp = await client.post(
        "/api/v1/dashboard/bundle-content",
        json={"product_ids": product_ids},
    )
    # Accept both 200 (streaming began) and 429 (rate limit in CI) as valid outcomes
    assert resp.status_code in (200, 429), resp.text


@pytest.mark.asyncio
async def test_bundle_content_empty_ids_returns_sse_error(client):
    """POST /bundle-content with empty product_ids → SSE error frame."""
    resp = await client.post(
        "/api/v1/dashboard/bundle-content",
        json={"product_ids": []},
    )
    # Should return 200 with an SSE error frame (consistent content-type)
    assert resp.status_code == 200
    assert "event-stream" in resp.headers.get("content-type", "")
    assert "error" in resp.text
