"""Integration tests for the Pazaryeri Komutanı (Marketplace Command Center).

Endpoints tested:
  GET  /api/v1/marketplaces                  — 3 accounts returned
  GET  /api/v1/marketplaces/overview         — platforms array with correct shape
  GET  /api/v1/marketplaces/listings?product_id=1 — 3 platform listings
  PATCH /api/v1/marketplaces/listings/{id}   — price update reflected on next GET
  PATCH with invalid status                  — 422 Unprocessable Entity

Uses a module-scoped SQLite test DB seeded with the full seeder (which now
includes marketplace_seed).  A dedicated client fixture is built here so that
the marketplace router is registered without needing to modify the shared
conftest.py (which is module-scoped and only loads other routers).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_BACKEND_ROOT = Path(__file__).parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


# ---------------------------------------------------------------------------
# Fixtures: engine → seeded DB → client
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def mkt_engine(tmp_path_factory):
    """Async SQLite engine for marketplace integration tests."""
    db_path = tmp_path_factory.mktemp("mkt_integration") / "mkt_test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    import app.db.models  # noqa: F401 — side-effect: registers all models incl. marketplace
    from app.db.session import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def mkt_session_factory(mkt_engine):
    return async_sessionmaker(mkt_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def mkt_seeded_factory(mkt_engine, mkt_session_factory):
    """Run the full seeder (including marketplace_seed) once."""
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with mkt_session_factory() as session:
        await reseed(session, False)

    return mkt_session_factory


@pytest_asyncio.fixture(scope="module")
async def mkt_client(mkt_seeded_factory):
    """AsyncClient wired to a test FastAPI app that includes the marketplace router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.marketplaces as mkt_mod
    import app.api.v1.products as prod_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI marketplace integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with mkt_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db

    # Products router needed to resolve product IDs in some tests
    test_app.include_router(prod_mod.router, prefix="/api/v1")
    test_app.include_router(mkt_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _first_listing_id(mkt_client) -> int:
    """Return the first listing id found in the seeded DB via the product 1 comparison."""
    resp = await mkt_client.get("/api/v1/marketplaces/listings?product_id=1")
    assert resp.status_code == 200, resp.text
    listings = resp.json()["listings_by_platform"]
    assert len(listings) > 0
    return listings[0]["id"]


# ---------------------------------------------------------------------------
# Test cases
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_marketplaces_returns_three_accounts(mkt_client):
    """GET /marketplaces returns exactly 3 marketplace accounts."""
    resp = await mkt_client.get("/api/v1/marketplaces")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) == 3


@pytest.mark.asyncio
async def test_list_marketplaces_account_shape(mkt_client):
    """Each account in GET /marketplaces has the expected fields."""
    resp = await mkt_client.get("/api/v1/marketplaces")
    assert resp.status_code == 200
    accounts = resp.json()
    codes = {acc["code"] for acc in accounts}
    assert codes == {"trendyol", "hepsiburada", "n11"}
    for acc in accounts:
        assert "listing_count" in acc
        assert isinstance(acc["listing_count"], int)
        assert acc["listing_count"] > 0
        assert "commission_rate" in acc
        assert "color_hex" in acc


@pytest.mark.asyncio
async def test_marketplace_overview_shape(mkt_client):
    """GET /marketplaces/overview returns the correct top-level shape."""
    resp = await mkt_client.get("/api/v1/marketplaces/overview")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert "platforms" in data
    assert "total_revenue_cents" in data
    assert "total_listings" in data

    platforms = data["platforms"]
    assert isinstance(platforms, list)
    assert len(platforms) == 3

    for p in platforms:
        assert "name" in p
        assert "code" in p
        assert "list_count" in p
        assert "active_count" in p
        assert "total_revenue_cents" in p
        assert "avg_price_cents" in p
        assert "top_products" in p
        assert "weak_products" in p


@pytest.mark.asyncio
async def test_marketplace_overview_total_listings(mkt_client):
    """total_listings should be 90 (30 products × 3 platforms)."""
    resp = await mkt_client.get("/api/v1/marketplaces/overview")
    assert resp.status_code == 200
    data = resp.json()
    # 30 products × 3 platforms = 90 listings
    assert data["total_listings"] == 90


@pytest.mark.asyncio
async def test_product_listings_returns_three_platforms(mkt_client):
    """GET /marketplaces/listings?product_id=1 returns listings for all 3 platforms."""
    resp = await mkt_client.get("/api/v1/marketplaces/listings?product_id=1")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    assert "listings_by_platform" in data
    listings = data["listings_by_platform"]
    assert len(listings) == 3

    codes = {lst["marketplace_code"] for lst in listings}
    assert codes == {"trendyol", "hepsiburada", "n11"}


@pytest.mark.asyncio
async def test_product_listings_best_worst_fields(mkt_client):
    """Comparison response must include best_platform_code and worst_platform_code."""
    resp = await mkt_client.get("/api/v1/marketplaces/listings?product_id=1")
    assert resp.status_code == 200
    data = resp.json()
    assert "best_platform_code" in data
    assert "worst_platform_code" in data
    assert data["best_platform_code"] in {"trendyol", "hepsiburada", "n11"}
    assert data["worst_platform_code"] in {"trendyol", "hepsiburada", "n11"}


@pytest.mark.asyncio
async def test_product_listings_404_for_missing_product(mkt_client):
    """GET /marketplaces/listings?product_id=999999 returns 404."""
    resp = await mkt_client.get("/api/v1/marketplaces/listings?product_id=999999")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_patch_listing_price_reflected_on_next_get(mkt_client):
    """PATCH a listing's price → the updated price is visible on the next GET."""
    listing_id = await _first_listing_id(mkt_client)

    new_price = 99999  # distinctive value unlikely to occur in seed data

    patch_resp = await mkt_client.patch(
        f"/api/v1/marketplaces/listings/{listing_id}",
        json={"listing_price_cents": new_price},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    body = patch_resp.json()
    assert body["listing"]["listing_price_cents"] == new_price
    assert body["listing"]["id"] == listing_id

    # Verify on next read
    get_resp = await mkt_client.get("/api/v1/marketplaces/listings?product_id=1")
    assert get_resp.status_code == 200
    listings = get_resp.json()["listings_by_platform"]
    updated = next((lst for lst in listings if lst["id"] == listing_id), None)
    assert updated is not None
    assert updated["listing_price_cents"] == new_price


@pytest.mark.asyncio
async def test_patch_listing_stock(mkt_client):
    """PATCH a listing's stock → new_stock is reflected in the response."""
    listing_id = await _first_listing_id(mkt_client)

    patch_resp = await mkt_client.patch(
        f"/api/v1/marketplaces/listings/{listing_id}",
        json={"listing_stock": 42},
    )
    assert patch_resp.status_code == 200, patch_resp.text
    assert patch_resp.json()["listing"]["listing_stock"] == 42


@pytest.mark.asyncio
async def test_patch_listing_invalid_status_returns_422(mkt_client):
    """PATCH with an invalid status value must return 422 Unprocessable Entity."""
    listing_id = await _first_listing_id(mkt_client)

    resp = await mkt_client.patch(
        f"/api/v1/marketplaces/listings/{listing_id}",
        json={"status": "invalid_status_value"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_listing_invalid_price_returns_422(mkt_client):
    """PATCH with listing_price_cents <= 0 must return 422."""
    listing_id = await _first_listing_id(mkt_client)

    resp = await mkt_client.patch(
        f"/api/v1/marketplaces/listings/{listing_id}",
        json={"listing_price_cents": 0},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_patch_listing_404_for_missing_listing(mkt_client):
    """PATCH /marketplaces/listings/999999 returns 404."""
    resp = await mkt_client.patch(
        "/api/v1/marketplaces/listings/999999",
        json={"listing_stock": 5},
    )
    assert resp.status_code == 404
