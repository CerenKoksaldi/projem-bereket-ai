"""Integration tests for the Öngörü Merkezi (Forecast Center) endpoints.

Endpoints tested:
  GET /api/v1/forecast/stockout-risk    — valid shape, at least 1 item if seeded
  GET /api/v1/forecast/churn-risk       — valid shape
  GET /api/v1/forecast/cashflow         — 60 points, end_balance_cents is integer
  GET /api/v1/forecast/demand?product_id=1&horizon_days=30 — 30 points

Uses a module-scoped SQLite test DB seeded with the full seeder.
A dedicated client fixture is used (mirrors test_marketplaces.py pattern).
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
async def forecast_engine(tmp_path_factory):
    """Async SQLite engine for forecast integration tests."""
    db_path = tmp_path_factory.mktemp("forecast_integration") / "forecast_test.db"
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
async def forecast_session_factory(forecast_engine):
    return async_sessionmaker(forecast_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def forecast_seeded_factory(forecast_engine, forecast_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with forecast_session_factory() as session:
        await reseed(session, False)

    return forecast_session_factory


@pytest_asyncio.fixture(scope="module")
async def forecast_client(forecast_seeded_factory):
    """AsyncClient wired to a test FastAPI app that includes the forecast router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.forecast as forecast_mod
    import app.api.v1.products as prod_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI forecast integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with forecast_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db

    test_app.include_router(prod_mod.router, prefix="/api/v1")
    test_app.include_router(forecast_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _first_product_id(forecast_client) -> int:
    resp = await forecast_client.get("/api/v1/products?limit=1")
    assert resp.status_code == 200, resp.text
    return resp.json()["items"][0]["id"]


# ---------------------------------------------------------------------------
# Stockout risk tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_stockout_risk_returns_200(forecast_client):
    """GET /forecast/stockout-risk returns HTTP 200."""
    resp = await forecast_client.get("/api/v1/forecast/stockout-risk")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_stockout_risk_valid_shape(forecast_client):
    """Response has 'items', 'high_count', 'medium_count' fields."""
    resp = await forecast_client.get("/api/v1/forecast/stockout-risk")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "high_count" in data
    assert "medium_count" in data
    assert isinstance(data["items"], list)
    assert isinstance(data["high_count"], int)
    assert isinstance(data["medium_count"], int)


@pytest.mark.asyncio
async def test_stockout_risk_at_least_one_item(forecast_client):
    """Seeded DB should produce at least one stockout risk item."""
    resp = await forecast_client.get("/api/v1/forecast/stockout-risk")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) >= 1


@pytest.mark.asyncio
async def test_stockout_risk_item_shape(forecast_client):
    """Each item must have the expected fields with correct types."""
    resp = await forecast_client.get("/api/v1/forecast/stockout-risk")
    assert resp.status_code == 200
    items = resp.json()["items"]
    if items:
        item = items[0]
        assert "product_id" in item
        assert "name" in item
        assert "category" in item
        assert "current_stock" in item
        assert "daily_velocity" in item
        assert "days_until_stockout" in item  # may be None
        assert "severity" in item
        assert item["severity"] in {"yüksek", "orta", "düşük"}


# ---------------------------------------------------------------------------
# Churn risk tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_churn_risk_returns_200(forecast_client):
    """GET /forecast/churn-risk returns HTTP 200."""
    resp = await forecast_client.get("/api/v1/forecast/churn-risk")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_churn_risk_valid_shape(forecast_client):
    """Response has 'items' and 'high_risk_count' fields."""
    resp = await forecast_client.get("/api/v1/forecast/churn-risk")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "high_risk_count" in data
    assert isinstance(data["items"], list)
    assert isinstance(data["high_risk_count"], int)


@pytest.mark.asyncio
async def test_churn_risk_item_shape(forecast_client):
    """Each churn item must have the expected fields."""
    resp = await forecast_client.get("/api/v1/forecast/churn-risk")
    assert resp.status_code == 200
    data = resp.json()
    items = data["items"]
    if items:
        item = items[0]
        assert "customer_id" in item
        assert "customer_email" in item
        assert "total_orders" in item
        assert "total_spent_cents" in item
        assert "days_since_last" in item
        assert "avg_days_between_orders" in item
        assert "predicted_clv_cents" in item
        assert "risk_score" in item
        assert 0 <= item["risk_score"] <= 100


@pytest.mark.asyncio
async def test_churn_risk_score_range(forecast_client):
    """risk_score for all items must be in [0, 100]."""
    resp = await forecast_client.get("/api/v1/forecast/churn-risk")
    assert resp.status_code == 200
    for item in resp.json()["items"]:
        assert 0 <= item["risk_score"] <= 100


# ---------------------------------------------------------------------------
# Cash flow tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_cashflow_returns_200(forecast_client):
    """GET /forecast/cashflow returns HTTP 200."""
    resp = await forecast_client.get("/api/v1/forecast/cashflow")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_cashflow_60_points(forecast_client):
    """Default horizon of 60 days → 60 CashFlowPoint entries."""
    resp = await forecast_client.get("/api/v1/forecast/cashflow")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) == 60


@pytest.mark.asyncio
async def test_cashflow_end_balance_is_integer(forecast_client):
    """end_balance_cents must be an integer."""
    resp = await forecast_client.get("/api/v1/forecast/cashflow")
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data["end_balance_cents"], int)


@pytest.mark.asyncio
async def test_cashflow_valid_shape(forecast_client):
    """Response must have all required top-level fields."""
    resp = await forecast_client.get("/api/v1/forecast/cashflow")
    assert resp.status_code == 200
    data = resp.json()
    assert "horizon_days" in data
    assert "starting_balance_cents" in data
    assert "points" in data
    assert "total_in_cents" in data
    assert "total_out_cents" in data
    assert "end_balance_cents" in data
    assert "first_danger_date" in data
    assert data["horizon_days"] == 60


@pytest.mark.asyncio
async def test_cashflow_point_shape(forecast_client):
    """Each CashFlowPoint must have all required fields."""
    resp = await forecast_client.get("/api/v1/forecast/cashflow")
    assert resp.status_code == 200
    point = resp.json()["points"][0]
    assert "date" in point
    assert "daily_in_cents" in point
    assert "daily_out_cents" in point
    assert "cumulative_cents" in point
    assert "is_danger" in point
    assert isinstance(point["is_danger"], bool)


# ---------------------------------------------------------------------------
# Demand forecast tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_demand_forecast_returns_200(forecast_client):
    """GET /forecast/demand?product_id=1 returns HTTP 200."""
    product_id = await _first_product_id(forecast_client)
    resp = await forecast_client.get(
        f"/api/v1/forecast/demand?product_id={product_id}&horizon_days=30"
    )
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_demand_forecast_30_points(forecast_client):
    """horizon_days=30 → 30 ForecastPoint entries."""
    product_id = await _first_product_id(forecast_client)
    resp = await forecast_client.get(
        f"/api/v1/forecast/demand?product_id={product_id}&horizon_days=30"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) == 30


@pytest.mark.asyncio
async def test_demand_forecast_valid_shape(forecast_client):
    """Response must have required top-level fields."""
    product_id = await _first_product_id(forecast_client)
    resp = await forecast_client.get(
        f"/api/v1/forecast/demand?product_id={product_id}&horizon_days=30"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "product_id" in data
    assert "product_name" in data
    assert "horizon_days" in data
    assert "daily_avg_last_30d" in data
    assert "trend_pct" in data
    assert "points" in data
    assert "total_predicted_units" in data
    assert data["horizon_days"] == 30
    assert isinstance(data["total_predicted_units"], int)


@pytest.mark.asyncio
async def test_demand_forecast_point_shape(forecast_client):
    """Each ForecastPoint must have date, predicted_units, lower_bound, upper_bound."""
    product_id = await _first_product_id(forecast_client)
    resp = await forecast_client.get(
        f"/api/v1/forecast/demand?product_id={product_id}&horizon_days=30"
    )
    assert resp.status_code == 200
    point = resp.json()["points"][0]
    assert "date" in point
    assert "predicted_units" in point
    assert "lower_bound" in point
    assert "upper_bound" in point
    assert point["lower_bound"] <= point["predicted_units"] <= point["upper_bound"]


@pytest.mark.asyncio
async def test_demand_forecast_custom_horizon(forecast_client):
    """horizon_days=14 → exactly 14 ForecastPoint entries."""
    product_id = await _first_product_id(forecast_client)
    resp = await forecast_client.get(
        f"/api/v1/forecast/demand?product_id={product_id}&horizon_days=14"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) == 14
