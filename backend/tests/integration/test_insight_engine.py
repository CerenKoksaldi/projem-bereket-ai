"""Integration tests for the Bereket Insight Engine.

Covers:
  - services.insight_engine.gather_insight_signals — service-level fan-out.
  - GET /api/v1/dashboard/insight — SSE streaming with Groq mocked.

Mirrors the fixture pattern used by ``test_dashboard_kpis.py`` so the seeded
DB and SSE plumbing match the existing test suite.
"""

from __future__ import annotations

import json as _json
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
# Fixtures (mirror test_dashboard_kpis.py)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def insight_engine_db(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("insight_engine") / "insight_test.db"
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
async def insight_session_factory(insight_engine_db):
    return async_sessionmaker(insight_engine_db, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_insight_factory(insight_engine_db, insight_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with insight_session_factory() as session:
        await reseed(session, False)

    return insight_session_factory


@pytest_asyncio.fixture(scope="module")
async def insight_client(seeded_insight_factory):
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.dashboard as dash_mod
    from app.db.session import get_db

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI Insight integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with seeded_insight_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(dash_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _make_mock_stream(tokens: list[str], prompt_tokens: int = 10, completion_tokens: int = 20):
    async def _aiter():
        for i, token in enumerate(tokens):
            chunk = MagicMock()
            chunk.choices = [MagicMock()]
            chunk.choices[0].delta.content = token
            if i == len(tokens) - 1:
                chunk.x_groq = MagicMock()
                chunk.x_groq.usage = MagicMock()
                chunk.x_groq.usage.prompt_tokens = prompt_tokens
                chunk.x_groq.usage.completion_tokens = completion_tokens
            else:
                chunk.x_groq = None
            yield chunk

    return _aiter()


# ---------------------------------------------------------------------------
# Service-level tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_gather_insight_signals_returns_pydantic_model(seeded_insight_factory):
    """Service returns an InsightSignals instance with the expected schema."""
    from app.schemas.insight import InsightSignals
    from app.services.insight_engine import gather_insight_signals

    async with seeded_insight_factory() as session:
        signals = await gather_insight_signals(session, profile_id=1)

    assert isinstance(signals, InsightSignals)
    # All four signal groups present (None values are OK; only schema matters)
    for field in (
        "cashflow_danger_date",
        "cashflow_days_until_danger",
        "top_stockout_product",
        "top_stockout_severity",
        "top_stockout_days",
        "top_idle_product",
        "top_idle_locked_tl",
        "competitor_product_name",
        "competitor_price_gap_pct",
    ):
        assert hasattr(signals, field), f"Missing signal field: {field}"


@pytest.mark.asyncio
async def test_gather_insight_signals_yields_at_least_one_signal(seeded_insight_factory):
    """With seeded data, at least one of the four signal groups should fire."""
    from app.services.insight_engine import gather_insight_signals

    async with seeded_insight_factory() as session:
        signals = await gather_insight_signals(session, profile_id=1)

    has_any_signal = any(
        [
            signals.cashflow_danger_date is not None,
            signals.top_stockout_product is not None,
            signals.top_idle_product is not None,
            signals.competitor_product_name is not None,
        ]
    )
    assert has_any_signal, "Expected at least one signal on the seeded dataset"


# ---------------------------------------------------------------------------
# Endpoint tests (Groq mocked)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_insight_endpoint_streams_delta_and_done(insight_client):
    """GET /api/v1/dashboard/insight returns SSE with delta + done frames."""
    mock_stream = _make_mock_stream(["Nakit", " baskı altında"])
    mock_create = AsyncMock(return_value=mock_stream)

    mock_client = MagicMock()
    mock_client.chat = MagicMock()
    mock_client.chat.completions = MagicMock()
    mock_client.chat.completions.create = mock_create

    with patch("app.api.v1.dashboard.get_groq_client", return_value=mock_client):
        with patch("app.api.v1.dashboard.ensure_budget", new_callable=AsyncMock):
            with patch("app.api.v1.dashboard.record_usage", new_callable=AsyncMock):
                resp = await insight_client.get(
                    "/api/v1/dashboard/insight",
                    headers={"Accept": "text/event-stream"},
                )

    assert resp.status_code == 200, resp.text
    body = resp.text

    deltas: list[str] = []
    done_seen = False
    for frame in body.split("\n\n"):
        frame = frame.strip()
        if not frame.startswith("data:"):
            continue
        payload = _json.loads(frame[len("data:") :].strip())
        if "delta" in payload:
            deltas.append(payload["delta"])
        elif payload.get("done") is True:
            done_seen = True
            assert "usage" in payload, "done frame missing usage"

    assert "".join(deltas) == "Nakit baskı altında"
    assert done_seen, "expected a {done: true} terminator frame"
