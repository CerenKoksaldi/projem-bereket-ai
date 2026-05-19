"""Integration tests for the three new backend features.

  - PATCH /api/v1/products/{id}/stock  (Feature 2: stock adjustment)
  - GET  /api/v1/orders/{id}/invoice   (Feature 3: PDF invoice)
  - GET  /api/v1/orders/{id}/cargo-label (Feature 3: cargo label)

The risk-analysis SSE endpoint (Feature 1) requires a live Groq key and is
not tested here — it is covered by unit tests on the prompt builder and by
the budget/SSE helpers that are already tested in test_groq_budget.py and
test_chat.py.

All tests use the module-scoped ``client`` fixture from conftest.py which
provides a seeded SQLite database.
"""

from __future__ import annotations

import pytest

_PDF_MAGIC = b"%PDF-"


# ---------------------------------------------------------------------------
# Helpers: discover a real product ID and order ID from the seeded data
# ---------------------------------------------------------------------------


async def _first_product_id(client) -> int:
    resp = await client.get("/api/v1/products?limit=1")
    assert resp.status_code == 200
    return resp.json()["items"][0]["id"]


async def _first_order_id(client) -> int:
    resp = await client.get("/api/v1/orders?limit=1")
    assert resp.status_code == 200
    return resp.json()["items"][0]["id"]


# ---------------------------------------------------------------------------
# Feature 2: stock adjustment
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stock_adjust_add(client):
    """PATCH /stock with positive delta increases stock_quantity."""
    product_id = await _first_product_id(client)

    # Read current stock
    resp = await client.get("/api/v1/products?limit=1")
    original_stock = resp.json()["items"][0]["stock_quantity"]

    # Add 10
    patch_resp = await client.patch(
        f"/api/v1/products/{product_id}/stock",
        json={"delta": 10},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    body = patch_resp.json()
    assert body["product_id"] == product_id
    assert body["new_stock_quantity"] == original_stock + 10


@pytest.mark.asyncio
async def test_stock_adjust_remove(client):
    """PATCH /stock with negative delta decreases stock_quantity."""
    product_id = await _first_product_id(client)

    # First ensure there's stock to remove
    await client.patch(f"/api/v1/products/{product_id}/stock", json={"delta": 50})

    # Now read current stock
    resp = await client.get("/api/v1/products?limit=1")
    current_stock = resp.json()["items"][0]["stock_quantity"]

    patch_resp = await client.patch(
        f"/api/v1/products/{product_id}/stock",
        json={"delta": -5},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    body = patch_resp.json()
    assert body["new_stock_quantity"] == current_stock - 5


@pytest.mark.asyncio
async def test_stock_adjust_clamps_to_zero(client):
    """Removing more than available stock clamps to 0, not negative."""
    product_id = await _first_product_id(client)

    patch_resp = await client.patch(
        f"/api/v1/products/{product_id}/stock",
        json={"delta": -999999},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    body = patch_resp.json()
    assert body["new_stock_quantity"] == 0


@pytest.mark.asyncio
async def test_stock_adjust_404_for_missing_product(client):
    """PATCH /stock on a non-existent product returns 404."""
    resp = await client.patch("/api/v1/products/999999/stock", json={"delta": 1})
    assert resp.status_code == 404
    assert "bulunamadı" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_stock_adjust_response_shape(client):
    """Response must have product_id and new_stock_quantity."""
    product_id = await _first_product_id(client)
    resp = await client.patch(
        f"/api/v1/products/{product_id}/stock",
        json={"delta": 0},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "product_id" in body
    assert "new_stock_quantity" in body
    assert isinstance(body["product_id"], int)
    assert isinstance(body["new_stock_quantity"], int)


# ---------------------------------------------------------------------------
# Feature 3: PDF invoice
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_invoice_returns_pdf_content_type(client):
    """GET /orders/{id}/invoice responds with application/pdf."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/invoice")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"


@pytest.mark.asyncio
async def test_invoice_is_valid_pdf(client):
    """Response body starts with the PDF magic bytes."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/invoice")
    assert resp.content[:5] == _PDF_MAGIC


@pytest.mark.asyncio
async def test_invoice_has_attachment_header(client):
    """Content-Disposition must be an attachment with a .pdf filename."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/invoice")
    disposition = resp.headers.get("content-disposition", "")
    assert "attachment" in disposition
    assert ".pdf" in disposition


@pytest.mark.asyncio
async def test_invoice_404_for_missing_order(client):
    """GET /orders/999999/invoice returns 404."""
    resp = await client.get("/api/v1/orders/999999/invoice")
    assert resp.status_code == 404
    assert "bulunamadı" in resp.json()["detail"]


# ---------------------------------------------------------------------------
# Feature 3: cargo label
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cargo_label_returns_pdf_content_type(client):
    """GET /orders/{id}/cargo-label responds with application/pdf."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/cargo-label")
    assert resp.status_code == 200, resp.text
    assert resp.headers["content-type"] == "application/pdf"


@pytest.mark.asyncio
async def test_cargo_label_is_valid_pdf(client):
    """Response body starts with the PDF magic bytes."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/cargo-label")
    assert resp.content[:5] == _PDF_MAGIC


@pytest.mark.asyncio
async def test_cargo_label_has_attachment_header(client):
    """Content-Disposition must be an attachment with a .pdf filename."""
    order_id = await _first_order_id(client)
    resp = await client.get(f"/api/v1/orders/{order_id}/cargo-label")
    disposition = resp.headers.get("content-disposition", "")
    assert "attachment" in disposition
    assert ".pdf" in disposition


@pytest.mark.asyncio
async def test_cargo_label_404_for_missing_order(client):
    """GET /orders/999999/cargo-label returns 404."""
    resp = await client.get("/api/v1/orders/999999/cargo-label")
    assert resp.status_code == 404
    assert "bulunamadı" in resp.json()["detail"]
