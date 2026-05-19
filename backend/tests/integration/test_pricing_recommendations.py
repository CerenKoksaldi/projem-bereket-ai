"""Integration tests for Phase 22 — GET /api/v1/finance/pricing-recommendations.

Endpoints tested:
  GET /api/v1/finance/pricing-recommendations — 200 + correct schema
  GET /api/v1/finance/pricing-recommendations — increases/decreases are lists
  GET /api/v1/finance/pricing-recommendations — each recommendation has required fields
  GET /api/v1/finance/pricing-recommendations — action values are 'increase' or 'decrease'
  GET /api/v1/finance/pricing-recommendations — total counts are <= top_n (8)
  GET /api/v1/finance/pricing-recommendations — suggested prices are sane (> 0)

Uses an isolated module-scoped SQLite DB seeded with the full seeder.
Pattern follows integration-test-isolated-db-pattern.md.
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
# Fixtures — isolated DB + client
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def pricing_engine(tmp_path_factory):
    """Async SQLite engine for pricing recommendations integration tests."""
    db_path = tmp_path_factory.mktemp("pricing") / "pricing_test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    import app.db.models  # noqa: F401 — registers all models
    from app.db.session import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def pricing_session_factory(pricing_engine):
    return async_sessionmaker(pricing_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def pricing_seeded_factory(pricing_engine, pricing_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with pricing_session_factory() as session:
        await reseed(session, False)

    return pricing_session_factory


@pytest_asyncio.fixture(scope="module")
async def pricing_client(pricing_seeded_factory):
    """AsyncClient wired to a test FastAPI app that includes the finance router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.finance as finance_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI pricing integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with pricing_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(finance_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


_PRICING_URL = "/api/v1/finance/pricing-recommendations"


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_pricing_recommendations_returns_200(pricing_client):
    """GET /finance/pricing-recommendations returns HTTP 200."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_pricing_recommendations_top_level_shape(pricing_client):
    """Response has all required top-level fields with correct types."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    assert "increases" in data
    assert "decreases" in data
    assert "total_expected_gain_cents" in data
    assert "total_expected_savings_cents" in data

    assert isinstance(data["increases"], list)
    assert isinstance(data["decreases"], list)
    assert isinstance(data["total_expected_gain_cents"], int)
    assert isinstance(data["total_expected_savings_cents"], int)


@pytest.mark.asyncio
async def test_pricing_recommendations_have_products(pricing_client):
    """With seeded data, at least one recommendation bucket must be non-empty."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()
    total_recs = len(data["increases"]) + len(data["decreases"])
    assert total_recs > 0, "Seeded data should produce at least one pricing recommendation"


@pytest.mark.asyncio
async def test_pricing_recommendation_item_fields(pricing_client):
    """Each PricingRecommendation item must have all required fields."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    all_recs = data["increases"] + data["decreases"]
    required_fields = {
        "product_id",
        "product_name",
        "current_price_cents",
        "suggested_price_cents",
        "change_pct",
        "action",
        "velocity_30d",
        "stock_quantity",
        "expected_monthly_revenue_delta_cents",
        "confidence",
        "rationale",
    }

    for rec in all_recs:
        for field in required_fields:
            assert field in rec, f"Missing field '{field}' in recommendation: {rec}"


@pytest.mark.asyncio
async def test_pricing_action_values_are_valid(pricing_client):
    """Action must be 'increase' or 'decrease' — never anything else."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    for rec in data["increases"]:
        assert rec["action"] == "increase", f"Expected 'increase', got {rec['action']!r}"

    for rec in data["decreases"]:
        assert rec["action"] == "decrease", f"Expected 'decrease', got {rec['action']!r}"


@pytest.mark.asyncio
async def test_pricing_recommendations_capped_at_top_n(pricing_client):
    """Each bucket must have at most 8 recommendations (default top_n)."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["increases"]) <= 8
    assert len(data["decreases"]) <= 8


@pytest.mark.asyncio
async def test_pricing_suggested_prices_are_positive(pricing_client):
    """suggested_price_cents must be > 0 for every recommendation."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    for rec in data["increases"] + data["decreases"]:
        assert rec["suggested_price_cents"] > 0, (
            f"Non-positive suggested_price for product_id={rec['product_id']}"
        )


@pytest.mark.asyncio
async def test_pricing_confidence_in_range(pricing_client):
    """confidence must be between 0.0 and 1.0 inclusive."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    for rec in data["increases"] + data["decreases"]:
        assert 0.0 <= rec["confidence"] <= 1.0, (
            f"confidence out of range for product_id={rec['product_id']}: {rec['confidence']}"
        )


@pytest.mark.asyncio
async def test_pricing_increase_suggested_higher_than_current(pricing_client):
    """For 'increase' recommendations, suggested_price_cents > current_price_cents."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    for rec in data["increases"]:
        assert rec["suggested_price_cents"] > rec["current_price_cents"], (
            f"Increase recommendation has suggested <= current for product_id={rec['product_id']}"
        )


@pytest.mark.asyncio
async def test_pricing_decrease_suggested_lower_than_current(pricing_client):
    """For 'decrease' recommendations, suggested_price_cents < current_price_cents."""
    resp = await pricing_client.get(_PRICING_URL)
    assert resp.status_code == 200
    data = resp.json()

    for rec in data["decreases"]:
        assert rec["suggested_price_cents"] < rec["current_price_cents"], (
            f"Decrease recommendation has suggested >= current for product_id={rec['product_id']}"
        )
