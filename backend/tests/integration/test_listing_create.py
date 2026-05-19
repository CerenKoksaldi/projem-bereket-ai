"""Integration tests for the AI Listing Generator — product creation endpoint.

Three required cases:
  (a) POST /products with valid payload → 201, product appears in GET /products
  (b) POST with duplicate code → 409
  (c) POST with negative price → 422

The SSE /generate-listing endpoint is NOT tested here because it requires
a live Groq API key. Prompt logic is covered by test_urun_listing_prompt.py
and streaming/budget patterns are covered by test_groq_budget.py + test_chat.py.

Uses its own module-scoped fixtures (fresh isolated DB — no seed data needed).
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
# Fixtures — fresh empty DB (no seed required)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def listing_engine(tmp_path_factory):
    """Async SQLite engine on a temp file — empty schema, no seed data.

    A single BusinessProfile (id=1) is inserted so FK-referencing inserts
    (Product, Order, etc.) satisfy the NOT NULL constraint.
    """
    db_path = tmp_path_factory.mktemp("listing") / "listing_test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    import app.db.models  # noqa: F401 — registers all models with Base
    from app.db.models.business_profile import BusinessProfile
    from app.db.session import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Insert a default BusinessProfile so FK NOT NULL constraints are satisfied.
    async with AsyncSession(engine) as session:
        session.add(
            BusinessProfile(
                id=1,
                name="Test Atölyesi",
                sector="test",
                category_focus=[],
                description=None,
                founded_year=None,
                language="tr",
                is_active=True,
            )
        )
        await session.commit()

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def listing_session_factory(listing_engine):
    return async_sessionmaker(listing_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def listing_client(listing_session_factory):
    """AsyncClient wired to a minimal FastAPI app with only the products router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.products as prod_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="listing-create integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with listing_session_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(prod_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_VALID_PAYLOAD: dict = {
    "code": "TST-001",
    "name": "El Yapımı Lavanta Mumu",
    "category": "Mum",
    "price_cents": 29900,
    "cost_cents": 8500,
    "stock_quantity": 10,
    "materials": ["soya mumu", "lavanta yagi"],
    "is_vegan": True,
    "is_handmade": True,
    # Faz 2: mum-spesifik alanlar artık attributes JSON içinde
    "attributes": {"burn_time_hours": 40, "scent": "lavanta"},
    "weight_grams": 200,
    "short_description": "El yapımı soya mumu, lavanta aromali.",
    "long_description": "Uzun açıklama metni.",
    "seo_keywords": ["el-yapimi", "lavanta", "soya-mumu"],
}


# ---------------------------------------------------------------------------
# (a) Valid payload → 201 + appears in GET
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_product_returns_201(listing_client):
    resp = await listing_client.post("/api/v1/products", json=_VALID_PAYLOAD)
    assert resp.status_code == 201, resp.text


@pytest.mark.asyncio
async def test_created_product_in_get_list(listing_client):
    # Ensure product exists (create if needed — idempotent via unique code)
    await listing_client.post("/api/v1/products", json=_VALID_PAYLOAD)

    resp = await listing_client.get("/api/v1/products")
    assert resp.status_code == 200
    codes = [p["code"] for p in resp.json()["items"]]
    assert _VALID_PAYLOAD["code"] in codes


@pytest.mark.asyncio
async def test_created_product_fields_match(listing_client):
    """Response body must reflect the submitted payload fields."""
    payload = {**_VALID_PAYLOAD, "code": "TST-FIELDS"}
    resp = await listing_client.post("/api/v1/products", json=payload)
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["code"] == payload["code"]
    assert body["name"] == payload["name"]
    assert body["price_cents"] == payload["price_cents"]
    assert body["currency"] == "TRY"
    assert body["rating_avg"] is None
    assert body["rating_count"] == 0
    assert body["images"] == []


# ---------------------------------------------------------------------------
# (b) Duplicate code → 409
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_duplicate_code_returns_409(listing_client):
    payload = {**_VALID_PAYLOAD, "code": "TST-DUP"}
    # First insert — must succeed
    resp1 = await listing_client.post("/api/v1/products", json=payload)
    assert resp1.status_code == 201, resp1.text

    # Second insert with same code — must fail
    resp2 = await listing_client.post("/api/v1/products", json=payload)
    assert resp2.status_code == 409, resp2.text


# ---------------------------------------------------------------------------
# (c) Negative price → 422
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_negative_price_returns_422(listing_client):
    payload = {**_VALID_PAYLOAD, "code": "TST-NEG", "price_cents": -100}
    resp = await listing_client.post("/api/v1/products", json=payload)
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_negative_cost_returns_422(listing_client):
    payload = {**_VALID_PAYLOAD, "code": "TST-NEGCOST", "cost_cents": -1}
    resp = await listing_client.post("/api/v1/products", json=payload)
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_zero_price_returns_422(listing_client):
    """price_cents=0 must also be rejected (validator requires > 0)."""
    payload = {**_VALID_PAYLOAD, "code": "TST-ZERO", "price_cents": 0}
    resp = await listing_client.post("/api/v1/products", json=payload)
    assert resp.status_code == 422, resp.text
