"""Integration tests for Phase 20: GET /api/v1/finance/idle-capital.

Endpoints tested:
  GET /api/v1/finance/idle-capital              — 200 + correct schema
  GET /api/v1/finance/idle-capital              — total_inventory_value_cents > 0
  GET /api/v1/finance/idle-capital              — slow_movers is a list
  GET /api/v1/finance/idle-capital              — freshness_ratio in [0, 1]
  GET /api/v1/finance/action-plan               — still returns SSE (backward-compat)

Uses an isolated module-scoped SQLite DB seeded with the full seeder.
Pattern follows test_finance_product_breakdown.py (memory: integration-test-isolated-db-pattern.md).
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
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def idle_engine(tmp_path_factory):
    """Async SQLite engine for idle-capital integration tests."""
    db_path = tmp_path_factory.mktemp("idle_capital") / "idle_test.db"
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
async def idle_session_factory(idle_engine):
    return async_sessionmaker(idle_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def idle_seeded_factory(idle_engine, idle_session_factory):
    """Run the full seeder once."""
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with idle_session_factory() as session:
        await reseed(session, False)

    return idle_session_factory


@pytest_asyncio.fixture(scope="module")
async def idle_client(idle_seeded_factory):
    """AsyncClient wired to a test FastAPI app with the finance router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.finance as finance_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI idle-capital integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with idle_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(finance_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Endpoint URL constant
# ---------------------------------------------------------------------------

_IDLE_URL = "/api/v1/finance/idle-capital"
_ACTION_URL = "/api/v1/finance/action-plan"


# ---------------------------------------------------------------------------
# 1. HTTP 200 + schema shape
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_idle_capital_returns_200(idle_client):
    """GET /finance/idle-capital returns HTTP 200."""
    resp = await idle_client.get(_IDLE_URL)
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_idle_capital_response_schema(idle_client):
    """Response contains all required top-level fields with correct types."""
    resp = await idle_client.get(_IDLE_URL)
    assert resp.status_code == 200
    data = resp.json()

    required_fields = {
        "total_inventory_value_cents": int,
        "slow_movers_locked_cents": int,
        "active_inventory_cents": int,
        "freshness_ratio": (int, float),
        "slow_movers": list,
        "total_sku_count": int,
        "slow_sku_count": int,
    }
    for field, expected_type in required_fields.items():
        assert field in data, f"Missing field: {field}"
        assert isinstance(data[field], expected_type), (
            f"Field {field!r}: expected {expected_type}, got {type(data[field])}"
        )


# ---------------------------------------------------------------------------
# 2. total_inventory_value_cents > 0 with seeded data
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_idle_capital_total_inventory_nonzero(idle_client):
    """Seeded products have cost_cents and stock, so total inventory value must be > 0."""
    resp = await idle_client.get(_IDLE_URL)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_inventory_value_cents"] > 0, (
        "Expected non-zero total_inventory_value_cents with seeded product data"
    )


# ---------------------------------------------------------------------------
# 3. slow_movers is a list (possibly empty) with correct item shape
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_idle_capital_slow_movers_is_list(idle_client):
    """slow_movers must be a list; if non-empty, each item has the required fields."""
    resp = await idle_client.get(_IDLE_URL)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["slow_movers"], list)

    for item in data["slow_movers"]:
        assert isinstance(item["product_id"], int)
        assert isinstance(item["product_name"], str)
        assert isinstance(item["stock_quantity"], int)
        assert isinstance(item["cost_per_unit_cents"], int)
        assert isinstance(item["locked_cents"], int)
        assert isinstance(item["days_since_last_sale"], int)
        assert item["suggested_discount_pct"] in {10, 15, 25}


# ---------------------------------------------------------------------------
# 4. freshness_ratio in [0, 1]
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_idle_capital_freshness_ratio_bounds(idle_client):
    """freshness_ratio must be between 0.0 and 1.0 inclusive."""
    resp = await idle_client.get(_IDLE_URL)
    assert resp.status_code == 200
    ratio = resp.json()["freshness_ratio"]
    assert 0.0 <= ratio <= 1.0, f"freshness_ratio out of bounds: {ratio}"


# ---------------------------------------------------------------------------
# 5. Backward-compat: action-plan SSE still responds (no crash from new param)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_action_plan_still_responds(idle_client):
    """GET /finance/action-plan must still return 200 with text/event-stream content-type.

    We do not need a real Groq key — the endpoint returns an SSE error frame
    on upstream failure, which is still a 200 with the correct media type.
    """
    resp = await idle_client.get(_ACTION_URL + "?period=30d")
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers.get("content-type", "")
