"""Integration tests for GET /api/v1/competitors/matches.

All tests share the module-scoped ``client`` fixture from conftest.py which
seeds the database once and wires FastAPI to it via dependency override.
"""

from __future__ import annotations

import pytest


@pytest.mark.asyncio
async def test_matches_returns_our_product(client):
    """GET /competitors/matches?product_id=1 returns 200 with our_product.id == 1."""
    resp = await client.get("/api/v1/competitors/matches?product_id=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "our_product" in data
    assert data["our_product"]["id"] == 1


@pytest.mark.asyncio
async def test_matches_returns_up_to_3(client):
    """The competitors list must contain at most 3 entries."""
    resp = await client.get("/api/v1/competitors/matches?product_id=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "competitors" in data
    assert len(data["competitors"]) <= 3


@pytest.mark.asyncio
async def test_matches_404_on_unknown(client):
    """product_id=99999 must return 404."""
    resp = await client.get("/api/v1/competitors/matches?product_id=99999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_matches_price_diff(client):
    """price_diff_cents must equal competitor.price_cents - our_product.price_cents."""
    resp = await client.get("/api/v1/competitors/matches?product_id=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    our_price = data["our_product"]["price_cents"]
    for comp in data["competitors"]:
        expected_diff = comp["price_cents"] - our_price
        assert comp["price_diff_cents"] == expected_diff, (
            f"Expected price_diff_cents={expected_diff} for competitor {comp['id']}, "
            f"got {comp['price_diff_cents']}"
        )
