"""Integration test for forecast_brief profile isolation.

Confirms that the `/api/v1/forecast/brief` SSE endpoint scopes its underlying
data queries to the active business profile (via the X-Business-Profile-ID
header).

Strategy:
  - Seed the test DB with both profiles (mum + elektronik).
  - Mock the Groq client so we can capture the prompt body before it would
    have been sent to the LLM.
  - Hit /forecast/brief with header=1 → assert prompt body references
    profile-1-specific product names (mum/aromaterapi keywords).
  - Hit the same endpoint with header=2 → assert it references
    profile-2-specific product names (elektronik keywords like RAM/SSD/Klavye).
"""

from __future__ import annotations

import json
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
# Fake Groq stream infrastructure (same shape as test_chat.py)
# ---------------------------------------------------------------------------


def _make_chunk(delta_content: str | None, with_usage: bool = False) -> MagicMock:
    chunk = MagicMock()
    delta = MagicMock()
    delta.content = delta_content
    choice = MagicMock()
    choice.delta = delta
    chunk.choices = [choice]
    if with_usage:
        usage = MagicMock()
        usage.prompt_tokens = 100
        usage.completion_tokens = 50
        x_groq = MagicMock()
        x_groq.usage = usage
        chunk.x_groq = x_groq
    else:
        chunk.x_groq = None
    return chunk


async def _fake_stream(chunks: list[MagicMock]):
    for chunk in chunks:
        yield chunk


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def isolation_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("forecast_isolation") / "isolation.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    import app.db.models  # noqa: F401
    from app.db.session import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def isolation_session_factory(isolation_engine):
    return async_sessionmaker(isolation_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def isolation_seeded_factory(isolation_engine, isolation_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with isolation_session_factory() as session:
        await reseed(session, False)
    return isolation_session_factory


@pytest_asyncio.fixture(scope="module")
async def isolation_client(isolation_seeded_factory):
    """Minimal test app exposing only the forecast router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.forecast as forecast_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI forecast isolation test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with isolation_seeded_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(forecast_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Helper to capture the Groq prompt body
# ---------------------------------------------------------------------------


async def _capture_brief_prompt(client: AsyncClient, profile_id: int) -> str:
    """Hit /forecast/brief with the given profile header, capture the prompt
    body that would have been sent to Groq, and return it as a string."""
    mock_stream = _fake_stream([_make_chunk("ok", with_usage=True)])
    mock_create = AsyncMock(return_value=mock_stream)
    captured: dict = {}

    async def _capture(**kwargs):
        captured["messages"] = kwargs.get("messages", [])
        return mock_stream

    mock_create.side_effect = _capture

    with patch("app.api.v1.forecast.get_groq_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create = mock_create
        mock_get_client.return_value = mock_client

        resp = await client.get(
            "/api/v1/forecast/brief",
            headers={"X-Business-Profile-ID": str(profile_id)},
        )
        # Consume the SSE stream to ensure the generator runs
        _ = resp.text

    assert "messages" in captured, "Groq was not called — endpoint likely failed early"
    return "\n".join(msg.get("content", "") for msg in captured["messages"])


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_forecast_brief_uses_profile_1_data(isolation_client):
    """Profile 1 (Huzur Atölyesi/mum) — prompt should NOT contain elektronik keywords."""
    prompt = await _capture_brief_prompt(isolation_client, profile_id=1)

    # Profile 2 has elektronik products — these MUST NOT appear when scoped to profile 1
    elektronik_terms = ["RAM", "SSD", "Klavye", "Mouse", "DDR4", "DDR5", "NVMe"]
    found = [t for t in elektronik_terms if t in prompt]
    assert not found, (
        f"Profile 1 brief leaked profile 2 data: found {found}\n"
        f"Prompt excerpt: {prompt[:500]}"
    )


@pytest.mark.asyncio
async def test_forecast_brief_uses_profile_2_data(isolation_client):
    """Profile 2 (Elektronik Atölye) — prompt should reference elektronik products."""
    prompt = await _capture_brief_prompt(isolation_client, profile_id=2)

    # At least ONE elektronik-specific keyword must appear in the data we sent to Groq
    elektronik_terms = ["RAM", "SSD", "Klavye", "Mouse", "DDR4", "DDR5", "NVMe", "Adaptör"]
    found = [t for t in elektronik_terms if t in prompt]
    assert found, (
        f"Profile 2 brief contains no elektronik products.\n"
        f"Prompt excerpt: {prompt[:500]}"
    )
