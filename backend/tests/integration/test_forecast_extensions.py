"""Integration tests for Phase 21 forecast extension endpoints.

Endpoints tested:
  GET /api/v1/forecast/safety-stock        — SafetyStockList shape
  GET /api/v1/forecast/annual?product_id=N — AnnualForecast with 12 points
  GET /api/v1/forecast/annual?product_id=9999 — 404 for unknown product
  GET /api/v1/forecast/stockout-risk       — existing endpoint still works
  GET /api/v1/forecast/demand?product_id=N — existing endpoint still works

Uses an isolated SQLite test DB seeded once per module (mirrors test_forecast.py).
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
async def ext_engine(tmp_path_factory):
    """Async SQLite engine for forecast-extensions integration tests."""
    db_path = tmp_path_factory.mktemp("forecast_ext") / "forecast_ext.db"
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
async def ext_session_factory(ext_engine):
    return async_sessionmaker(ext_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def ext_seeded_factory(ext_engine, ext_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with ext_session_factory() as session:
        await reseed(session, False)

    return ext_session_factory


@pytest_asyncio.fixture(scope="module")
async def ext_client(ext_seeded_factory):
    """AsyncClient wired to a FastAPI app including the forecast router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.forecast as forecast_mod
    import app.api.v1.products as prod_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI forecast-ext integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with ext_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db

    test_app.include_router(prod_mod.router, prefix="/api/v1")
    test_app.include_router(forecast_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helper: pick a real product_id from seeded data
# ---------------------------------------------------------------------------


async def _first_product_id(client) -> int:
    resp = await client.get("/api/v1/products?limit=1")
    assert resp.status_code == 200, resp.text
    return resp.json()["items"][0]["id"]


# ---------------------------------------------------------------------------
# safety-stock endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_safety_stock_returns_200(ext_client):
    """GET /forecast/safety-stock returns HTTP 200."""
    resp = await ext_client.get("/api/v1/forecast/safety-stock")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_safety_stock_valid_shape(ext_client):
    """Response has 'items', 'lead_time_days', 'service_level' fields."""
    resp = await ext_client.get("/api/v1/forecast/safety-stock")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "lead_time_days" in data
    assert "service_level" in data
    assert isinstance(data["items"], list)
    assert data["lead_time_days"] == 7
    assert data["service_level"] == 0.95


@pytest.mark.asyncio
async def test_safety_stock_item_fields(ext_client):
    """Each SafetyStockItem must have all required fields with correct types."""
    resp = await ext_client.get("/api/v1/forecast/safety-stock")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert len(items) >= 1, "Seeded DB should produce at least one item"

    item = items[0]
    required = {
        "product_id", "product_name", "current_stock", "avg_daily_demand",
        "std_daily_demand", "safety_stock_units", "reorder_point",
        "lead_time_days", "service_level", "days_of_supply", "status",
    }
    for field in required:
        assert field in item, f"Missing field: {field}"

    assert item["status"] in {"yeterli", "yakinda_siparis", "ACIL"}
    assert item["safety_stock_units"] >= 0
    assert item["reorder_point"] >= 0
    assert item["days_of_supply"] >= 0


@pytest.mark.asyncio
async def test_safety_stock_sorted_by_urgency(ext_client):
    """ACIL items must come before yakinda_siparis, which come before yeterli."""
    resp = await ext_client.get("/api/v1/forecast/safety-stock")
    assert resp.status_code == 200
    items = resp.json()["items"]
    _order = {"ACIL": 0, "yakinda_siparis": 1, "yeterli": 2}
    statuses = [_order[i["status"]] for i in items]
    assert statuses == sorted(statuses), "Items are not sorted by urgency"


# ---------------------------------------------------------------------------
# annual forecast endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_annual_forecast_returns_200(ext_client):
    """GET /forecast/annual?product_id=N returns HTTP 200."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/annual?product_id={pid}")
    assert resp.status_code == 200, resp.text


@pytest.mark.asyncio
async def test_annual_forecast_12_points(ext_client):
    """Response contains exactly 12 MonthlyForecastPoint entries."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/annual?product_id={pid}")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) == 12


@pytest.mark.asyncio
async def test_annual_forecast_valid_shape(ext_client):
    """Response must have all top-level fields."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/annual?product_id={pid}")
    assert resp.status_code == 200
    data = resp.json()
    for field in ("product_id", "product_name", "points", "annual_total_units", "peak_month", "base_daily_avg"):
        assert field in data, f"Missing field: {field}"
    assert isinstance(data["annual_total_units"], int)
    assert data["annual_total_units"] >= 0


@pytest.mark.asyncio
async def test_annual_forecast_peak_month_consistent(ext_client):
    """peak_month must correspond to the point with highest forecasted_units."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/annual?product_id={pid}")
    assert resp.status_code == 200
    data = resp.json()
    peak_month = data["peak_month"]
    points = data["points"]
    peak_point = max(points, key=lambda p: p["forecasted_units"])
    assert peak_point["month"] == peak_month


@pytest.mark.asyncio
async def test_annual_forecast_bounds(ext_client):
    """Every point: lower_bound <= forecasted_units <= upper_bound."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/annual?product_id={pid}")
    assert resp.status_code == 200
    for pt in resp.json()["points"]:
        assert pt["lower_bound"] <= pt["forecasted_units"], (
            f"Month {pt['month']}: lower > forecasted"
        )
        assert pt["forecasted_units"] <= pt["upper_bound"], (
            f"Month {pt['month']}: forecasted > upper"
        )


@pytest.mark.asyncio
async def test_annual_forecast_unknown_product_404(ext_client):
    """GET /forecast/annual?product_id=9999 → 404 for nonexistent product."""
    resp = await ext_client.get("/api/v1/forecast/annual?product_id=9999")
    assert resp.status_code == 404, resp.text


# ---------------------------------------------------------------------------
# Regression: existing endpoints still work
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_existing_stockout_risk_still_works(ext_client):
    """Existing /forecast/stockout-risk endpoint not broken."""
    resp = await ext_client.get("/api/v1/forecast/stockout-risk")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data


@pytest.mark.asyncio
async def test_existing_demand_forecast_still_works(ext_client):
    """Existing /forecast/demand endpoint not broken."""
    pid = await _first_product_id(ext_client)
    resp = await ext_client.get(f"/api/v1/forecast/demand?product_id={pid}&horizon_days=30")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["points"]) == 30
