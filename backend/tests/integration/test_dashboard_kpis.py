"""Integration tests for Phase 4 Ana Panel endpoints.

GET /api/v1/dashboard/kpis  — KPI payload with Bereket Skoru
GET /api/v1/dashboard/summary — SSE streaming AI summary (mocked Groq)

These tests reuse the seeded DB from conftest.py but build their own minimal
FastAPI app so they don't conflict with the module-scoped ``client`` fixture
in ``test_endpoints.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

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
async def kpi_engine(tmp_path_factory):
    """Isolated SQLite engine for KPI integration tests."""
    db_path = tmp_path_factory.mktemp("kpi_integration") / "kpi_test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    import app.db.models  # noqa: F401 — register all models
    from app.db.session import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def kpi_session_factory(kpi_engine):
    return async_sessionmaker(kpi_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_kpi_factory(kpi_engine, kpi_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with kpi_session_factory() as session:
        await reseed(session, False)

    return kpi_session_factory


@pytest_asyncio.fixture(scope="module")
async def kpi_client(seeded_kpi_factory):
    """AsyncClient wired to a minimal FastAPI app with the dashboard router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.dashboard as dash_mod
    from app.db.session import get_db

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI KPI integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with seeded_kpi_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(dash_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# /kpis endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_dashboard_kpis_endpoint(kpi_client):
    """GET /api/v1/dashboard/kpis returns 200 with all required fields."""
    resp = await kpi_client.get("/api/v1/dashboard/kpis")
    assert resp.status_code == 200, resp.text
    data = resp.json()

    # Top-level fields
    for field in (
        "period",
        "total_revenue_cents",
        "order_count",
        "avg_basket_cents",
        "return_rate",
        "critical_stock_count",
        "nakit_omru_gun",
        "bereket",
    ):
        assert field in data, f"Missing top-level field: {field}"

    # Bereket sub-scores
    bereket = data["bereket"]
    for sub in ("finans", "operasyon", "musteri", "buyume", "genel"):
        assert sub in bereket, f"Missing bereket sub-score: {sub}"
        assert isinstance(bereket[sub], float), f"{sub} must be float"

    # Default period is 30d
    assert data["period"] == "30d"

    # Basic sanity — seeded DB has real orders
    assert data["order_count"] > 0
    assert data["total_revenue_cents"] > 0
    assert 0.0 <= data["return_rate"] <= 100.0
    assert 15 <= data["nakit_omru_gun"] <= 90


@pytest.mark.asyncio
async def test_dashboard_kpis_default_period(kpi_client):
    """Omitting period= defaults to 30d."""
    resp = await kpi_client.get("/api/v1/dashboard/kpis")
    assert resp.json()["period"] == "30d"


@pytest.mark.asyncio
async def test_dashboard_kpis_periods(kpi_client):
    """7d, 30d, and all periods all return 200 with valid shapes."""
    for period in ("7d", "30d", "all"):
        resp = await kpi_client.get(f"/api/v1/dashboard/kpis?period={period}")
        assert resp.status_code == 200, f"period={period}: {resp.text}"
        data = resp.json()
        assert data["period"] == period
        assert data["order_count"] >= 0
        assert data["total_revenue_cents"] >= 0

    # "all" must have >= orders than "30d" (more or equal rows)
    resp_30d = await kpi_client.get("/api/v1/dashboard/kpis?period=30d")
    resp_all = await kpi_client.get("/api/v1/dashboard/kpis?period=all")
    assert resp_all.json()["order_count"] >= resp_30d.json()["order_count"]
    assert resp_all.json()["total_revenue_cents"] >= resp_30d.json()["total_revenue_cents"]


@pytest.mark.asyncio
async def test_dashboard_kpis_invalid_period(kpi_client):
    """Passing an invalid period value returns 422 (Pydantic validation)."""
    resp = await kpi_client.get("/api/v1/dashboard/kpis?period=invalid")
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_dashboard_kpis_money_types(kpi_client):
    """total_revenue_cents and avg_basket_cents must be integers."""
    resp = await kpi_client.get("/api/v1/dashboard/kpis")
    data = resp.json()
    assert isinstance(data["total_revenue_cents"], int)
    assert isinstance(data["avg_basket_cents"], int)


@pytest.mark.asyncio
async def test_dashboard_kpis_bereket_genel_in_range(kpi_client):
    """Bereket genel score must be between 0 and 100."""
    resp = await kpi_client.get("/api/v1/dashboard/kpis")
    genel = resp.json()["bereket"]["genel"]
    assert 0.0 <= genel <= 100.0


# ---------------------------------------------------------------------------
# /summary endpoint tests (Groq mocked — no live API key needed)
# ---------------------------------------------------------------------------


def _make_mock_stream(tokens: list[str], prompt_tokens: int = 10, completion_tokens: int = 20):
    """Build an async-iterable mock of Groq streaming chunks."""

    async def _aiter():
        for i, token in enumerate(tokens):
            chunk = MagicMock()
            chunk.choices = [MagicMock()]
            chunk.choices[0].delta.content = token
            # Usage only on the last chunk
            if i == len(tokens) - 1:
                chunk.x_groq = MagicMock()
                chunk.x_groq.usage = MagicMock()
                chunk.x_groq.usage.prompt_tokens = prompt_tokens
                chunk.x_groq.usage.completion_tokens = completion_tokens
            else:
                chunk.x_groq = None
            yield chunk

    return _aiter()


@pytest.mark.asyncio
async def test_dashboard_summary_streams_delta_and_done(kpi_client):
    """GET /api/v1/dashboard/summary returns SSE with delta + done frames."""
    import json as _json

    mock_stream = _make_mock_stream(["Merhaba", " dünya"])
    mock_create = AsyncMock(return_value=mock_stream)

    mock_client = MagicMock()
    mock_client.chat = MagicMock()
    mock_client.chat.completions = MagicMock()
    mock_client.chat.completions.create = mock_create

    with patch("app.api.v1.dashboard.get_groq_client", return_value=mock_client):
        with patch("app.api.v1.dashboard.ensure_budget", new_callable=AsyncMock):
            with patch("app.api.v1.dashboard.record_usage", new_callable=AsyncMock):
                resp = await kpi_client.get(
                    "/api/v1/dashboard/summary",
                    headers={"Accept": "text/event-stream"},
                )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]

    # Parse SSE frames
    raw = resp.text
    frames = [
        _json.loads(line[len("data: "):])
        for line in raw.splitlines()
        if line.startswith("data: ")
    ]

    delta_frames = [f for f in frames if "delta" in f]
    done_frames = [f for f in frames if f.get("done") is True]

    assert len(delta_frames) >= 1, "Expected at least one delta frame"
    assert len(done_frames) == 1, "Expected exactly one done frame"
    assert "usage" in done_frames[0]
    assert done_frames[0]["usage"]["prompt_tokens"] == 10
    assert done_frames[0]["usage"]["completion_tokens"] == 20


@pytest.mark.asyncio
async def test_dashboard_summary_budget_exceeded(kpi_client):
    """When budget is exceeded the stream emits an error frame and closes."""
    import json as _json

    from app.services.groq_budget import BudgetExceededError

    with patch(
        "app.api.v1.dashboard.ensure_budget",
        new_callable=AsyncMock,
        side_effect=BudgetExceededError("limit"),
    ):
        resp = await kpi_client.get("/api/v1/dashboard/summary")

    assert resp.status_code == 200  # stream opened; error inside
    frames = [
        _json.loads(line[len("data: "):])
        for line in resp.text.splitlines()
        if line.startswith("data: ")
    ]
    error_frames = [f for f in frames if "error" in f]
    assert len(error_frames) == 1
    assert "limiti" in error_frames[0]["error"]
