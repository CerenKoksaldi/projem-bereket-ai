"""Integration tests: live API against an ephemeral SQLite database.

Fixtures (engine, seeding, client) are defined in conftest.py.
All tests receive the module-scoped ``client`` fixture.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_dashboard_counts_shape(client):
    """GET /api/v1/dashboard/counts returns all six keys as positive ints."""
    resp = await client.get("/api/v1/dashboard/counts")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    expected_keys = {"products", "orders", "order_items", "returns", "reviews", "competitors"}
    assert set(data.keys()) == expected_keys
    for key in expected_keys:
        assert isinstance(data[key], int), f"{key} should be int"
        assert data[key] > 0, f"{key} count should be > 0 after seeding"


@pytest.mark.asyncio
async def test_dashboard_counts_values(client):
    """Row counts must match the known CSV sizes."""
    resp = await client.get("/api/v1/dashboard/counts")
    data = resp.json()

    assert data["products"] == 30
    assert data["order_items"] == 1067
    assert data["returns"] == 25
    assert data["reviews"] == 168
    assert data["competitors"] == 69
    # unique order_ids: between 500 and 700 inclusive
    assert 500 <= data["orders"] <= 700


@pytest.mark.asyncio
async def test_products_list_shape(client):
    """GET /api/v1/products?limit=5 returns Page envelope with 5 items."""
    resp = await client.get("/api/v1/products?limit=5")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert data["limit"] == 5
    assert data["offset"] == 0
    assert data["total"] == 30
    assert len(data["items"]) == 5


@pytest.mark.asyncio
async def test_products_list_item_shape(client):
    """Each product item must carry the required fields with correct types."""
    resp = await client.get("/api/v1/products?limit=1")
    item = resp.json()["items"][0]

    required = {
        "id", "code", "name", "category", "price_cents", "cost_cents",
        "currency", "stock_quantity", "materials", "is_vegan", "is_handmade",
        "seo_keywords", "images", "rating_count", "created_at",
        "is_active", "is_bestseller", "tags",
    }
    for field in required:
        assert field in item, f"Missing field: {field}"

    assert item["currency"] == "TRY"
    assert isinstance(item["price_cents"], int)
    assert isinstance(item["materials"], list)


@pytest.mark.asyncio
async def test_products_sorted_by_code(client):
    """Products must be sorted code ASC — first item is MUM-001."""
    resp = await client.get("/api/v1/products?limit=5")
    items = resp.json()["items"]
    codes = [item["code"] for item in items]
    assert codes == sorted(codes)
    assert codes[0] == "MUM-001"


@pytest.mark.asyncio
async def test_orders_list_shape(client):
    """GET /api/v1/orders?limit=5 returns Page envelope with nested items list."""
    resp = await client.get("/api/v1/orders?limit=5")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert len(data["items"]) == 5

    order = data["items"][0]
    for field in {"id", "external_id", "customer_id", "order_date", "status",
                  "total_cents", "currency", "items"}:
        assert field in order, f"Missing order field: {field}"

    assert isinstance(order["items"], list)
    assert len(order["items"]) >= 1

    line_item = order["items"][0]
    for field in {"id", "product_id", "product_name_snapshot",
                  "quantity", "unit_price_cents", "subtotal_cents", "currency"}:
        assert field in line_item, f"Missing order_item field: {field}"


@pytest.mark.asyncio
async def test_orders_sorted_most_recent_first(client):
    """Orders are sorted by order_date DESC."""
    resp = await client.get("/api/v1/orders?limit=10")
    dates = [o["order_date"] for o in resp.json()["items"]]
    assert dates == sorted(dates, reverse=True)


@pytest.mark.asyncio
async def test_product_filter_by_category(client):
    """category= filter returns only products in that category."""
    resp = await client.get("/api/v1/products?category=aromaterapi&limit=50")
    data = resp.json()
    assert data["total"] > 0
    for item in data["items"]:
        assert item["category"] == "aromaterapi"


@pytest.mark.asyncio
async def test_returns_list_shape(client):
    """GET /api/v1/returns?limit=5 returns a proper Page envelope."""
    resp = await client.get("/api/v1/returns?limit=5")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["total"] == 25
    if data["items"]:
        ret = data["items"][0]
        for field in {"external_id", "reason_code", "refund_amount_cents", "refund_status"}:
            assert field in ret, f"Missing return field: {field}"


@pytest.mark.asyncio
async def test_mum001_price_in_api(client):
    """MUM-001 must be served with price_cents=25986 from the live API."""
    resp = await client.get("/api/v1/products?limit=1")
    item = resp.json()["items"][0]
    assert item["code"] == "MUM-001"
    assert item["price_cents"] == 25986
