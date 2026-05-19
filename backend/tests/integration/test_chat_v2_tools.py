"""Integration tests for chat v2 — Groq tool calling endpoint.

Covers:
  - Tool executors (get_product_performance, get_cashflow_status) against
    the seeded DB.
  - SSE streaming when the model emits a tool_call delta — the endpoint
    must execute the tool, append a role='tool' message and produce a
    final answer in a second stream.
  - SSE streaming when the model emits no tool_call — endpoint behaves
    like v1 (delta → done).
"""

from __future__ import annotations

import json as _json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_BACKEND_ROOT = Path(__file__).parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def chat_v2_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("chat_v2") / "chat_v2_test.db"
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
async def chat_v2_session_factory(chat_v2_engine):
    return async_sessionmaker(chat_v2_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_chat_v2_factory(chat_v2_engine, chat_v2_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with chat_v2_session_factory() as session:
        await reseed(session, False)

    return chat_v2_session_factory


@pytest_asyncio.fixture(scope="module")
async def chat_v2_client(seeded_chat_v2_factory):
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.chat_v2 as chat_v2_mod
    from app.db.session import get_db

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI chat v2 integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with seeded_chat_v2_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(chat_v2_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Mock helpers for Groq streaming chunks
# ---------------------------------------------------------------------------


def _text_chunk(text: str) -> MagicMock:
    chunk = MagicMock()
    choice = MagicMock()
    choice.delta = MagicMock()
    choice.delta.content = text
    choice.delta.tool_calls = None
    chunk.choices = [choice]
    chunk.x_groq = None
    return chunk


def _tool_call_chunk(
    index: int,
    call_id: str | None,
    name: str | None,
    arg_chunk: str | None,
) -> MagicMock:
    chunk = MagicMock()
    choice = MagicMock()
    choice.delta = MagicMock()
    choice.delta.content = None
    tc_delta = MagicMock()
    tc_delta.index = index
    tc_delta.id = call_id
    if name is not None or arg_chunk is not None:
        tc_delta.function = MagicMock()
        tc_delta.function.name = name
        tc_delta.function.arguments = arg_chunk
    else:
        tc_delta.function = None
    choice.delta.tool_calls = [tc_delta]
    chunk.choices = [choice]
    chunk.x_groq = None
    return chunk


def _usage_chunk(prompt: int, completion: int) -> MagicMock:
    chunk = MagicMock()
    chunk.choices = []
    chunk.x_groq = MagicMock()
    chunk.x_groq.usage = MagicMock()
    chunk.x_groq.usage.prompt_tokens = prompt
    chunk.x_groq.usage.completion_tokens = completion
    return chunk


async def _aiter(chunks: list[MagicMock]):
    for c in chunks:
        yield c


def _parse_sse(body: str) -> list[dict]:
    out: list[dict] = []
    for frame in body.split("\n\n"):
        frame = frame.strip()
        if not frame.startswith("data:"):
            continue
        payload = frame[len("data:") :].strip()
        if not payload:
            continue
        try:
            out.append(_json.loads(payload))
        except _json.JSONDecodeError:
            continue
    return out


# ---------------------------------------------------------------------------
# Tool executor tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_product_performance_returns_not_found_for_garbage(seeded_chat_v2_factory):
    from app.ai.chat_tools import execute_tool_call

    async with seeded_chat_v2_factory() as session:
        raw = await execute_tool_call(
            session, profile_id=1, name="get_product_performance",
            args={"product_name": "asdfghjkl-yokboyle-urun-zzzz"},
        )
    data = _json.loads(raw)
    assert data["status"] == "not_found"


@pytest.mark.asyncio
async def test_get_product_performance_returns_ok_for_real_product(seeded_chat_v2_factory):
    from app.ai.chat_tools import execute_tool_call
    from app.db.models.product import Product

    async with seeded_chat_v2_factory() as session:
        # Pick a unique full product name from the seeded DB
        product_name = (
            await session.execute(
                select(Product.name).where(Product.business_profile_id == 1).limit(1)
            )
        ).scalar_one()

        raw = await execute_tool_call(
            session, profile_id=1, name="get_product_performance",
            args={"product_name": product_name},
        )
    data = _json.loads(raw)
    # With the exact full name we may still see multiple matches if seed data
    # has near-duplicates. Either ok or multiple_matches is acceptable here.
    assert data["status"] in {"ok", "multiple_matches"}


@pytest.mark.asyncio
async def test_get_cashflow_status_returns_ok(seeded_chat_v2_factory):
    from app.ai.chat_tools import execute_tool_call

    async with seeded_chat_v2_factory() as session:
        raw = await execute_tool_call(
            session, profile_id=1, name="get_cashflow_status", args={}
        )
    data = _json.loads(raw)
    assert data["status"] == "ok"
    assert data["horizon_days"] == 7
    assert "starting_balance_tl" in data
    assert "ending_balance_tl" in data


# ---------------------------------------------------------------------------
# Endpoint tests (Groq mocked)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_v2_no_tool_call_falls_through_like_v1(chat_v2_client):
    """If the model emits text deltas and no tool_calls, SSE = delta+done only."""
    chunks = [_text_chunk("Merhaba"), _text_chunk(" dünya"), _usage_chunk(10, 20)]
    mock_create = AsyncMock(return_value=_aiter(chunks))

    mock_client = MagicMock()
    mock_client.chat = MagicMock()
    mock_client.chat.completions = MagicMock()
    mock_client.chat.completions.create = mock_create

    with patch("app.api.v1.chat_v2.get_groq_client", return_value=mock_client):
        with patch("app.api.v1.chat_v2.ensure_budget", new_callable=AsyncMock):
            with patch("app.api.v1.chat_v2.record_usage", new_callable=AsyncMock):
                resp = await chat_v2_client.post(
                    "/api/v1/chat/v2",
                    json={"messages": [{"role": "user", "content": "Selam"}]},
                )

    assert resp.status_code == 200
    frames = _parse_sse(resp.text)
    deltas = [f["delta"] for f in frames if "delta" in f]
    assert "".join(deltas) == "Merhaba dünya"
    assert any("tool_call" in f for f in frames) is False, (
        "no tool_call frame should be emitted when the model did not request one"
    )
    assert any(f.get("done") is True for f in frames)
    # Only one Groq.completions.create call when no tools are invoked
    assert mock_create.await_count == 1


@pytest.mark.asyncio
async def test_chat_v2_executes_tool_and_runs_second_pass(chat_v2_client):
    """When the model emits a tool_call delta, the endpoint must:
      - announce it as a tool_call SSE frame,
      - run the tool (mocked at executor),
      - announce a tool_result SSE frame,
      - launch a 2nd Groq stream for the final answer.
    """
    # Pass 1: a single tool_call streamed across two argument chunks
    pass1_chunks = [
        _tool_call_chunk(0, "call_abc", "get_cashflow_status", "{}"),
        _usage_chunk(8, 0),
    ]
    # Pass 2: the final assistant answer
    pass2_chunks = [
        _text_chunk("Nakit 7 günde bozulmuyor."),
        _usage_chunk(15, 12),
    ]

    mock_create = AsyncMock(side_effect=[_aiter(pass1_chunks), _aiter(pass2_chunks)])
    mock_client = MagicMock()
    mock_client.chat = MagicMock()
    mock_client.chat.completions = MagicMock()
    mock_client.chat.completions.create = mock_create

    fake_tool_result = _json.dumps(
        {
            "status": "ok",
            "horizon_days": 7,
            "starting_balance_tl": 1000.0,
            "ending_balance_tl": 1200.0,
            "first_danger_date": None,
            "days_until_danger": None,
        }
    )

    with patch("app.api.v1.chat_v2.get_groq_client", return_value=mock_client):
        with patch("app.api.v1.chat_v2.ensure_budget", new_callable=AsyncMock):
            with patch("app.api.v1.chat_v2.record_usage", new_callable=AsyncMock):
                with patch(
                    "app.api.v1.chat_v2.execute_tool_call",
                    new_callable=AsyncMock,
                    return_value=fake_tool_result,
                ) as mock_exec:
                    resp = await chat_v2_client.post(
                        "/api/v1/chat/v2",
                        json={
                            "messages": [
                                {"role": "user", "content": "Paramız yeter mi?"}
                            ]
                        },
                    )

    assert resp.status_code == 200
    frames = _parse_sse(resp.text)

    tool_calls = [f["tool_call"] for f in frames if "tool_call" in f]
    tool_results = [f["tool_result"] for f in frames if "tool_result" in f]
    deltas = [f["delta"] for f in frames if "delta" in f]

    assert len(tool_calls) == 1
    assert tool_calls[0]["name"] == "get_cashflow_status"
    assert tool_calls[0]["label"]  # human label populated

    assert len(tool_results) == 1
    assert tool_results[0]["id"] == tool_calls[0]["id"]
    assert "7 günlük" in tool_results[0]["preview"]

    assert "".join(deltas) == "Nakit 7 günde bozulmuyor."
    assert any(f.get("done") is True for f in frames)

    # Two Groq stream calls (with-tools + final answer)
    assert mock_create.await_count == 2
    mock_exec.assert_awaited_once()
