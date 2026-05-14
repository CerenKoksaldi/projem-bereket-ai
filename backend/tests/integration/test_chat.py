"""Integration tests for POST /api/v1/chat and GET /api/v1/chat/quick-questions.

Groq calls are mocked so the tests run without a live API key and without
hitting the real Groq service.

Tests:
  (a) Happy-path: stream emits delta frames then a done frame
  (b) 400 on last message not being user role
  (c) 400 on oversized message content
  (d) 400 on empty messages list (Pydantic min_length=1)
  (e) 503 on budget exhausted
  (f) GET /api/v1/chat/quick-questions returns 3 items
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
# Fake Groq streaming infrastructure
# ---------------------------------------------------------------------------


def _make_chunk(delta_content: str | None = None, with_usage: bool = False) -> MagicMock:
    """Build a mock ChatCompletionChunk that behaves like the Groq SDK type."""
    chunk = MagicMock()

    # choices[0].delta.content
    delta = MagicMock()
    delta.content = delta_content
    choice = MagicMock()
    choice.delta = delta
    chunk.choices = [choice]

    # x_groq.usage (only on the final chunk)
    if with_usage:
        usage = MagicMock()
        usage.prompt_tokens = 120
        usage.completion_tokens = 45
        x_groq = MagicMock()
        x_groq.usage = usage
        chunk.x_groq = x_groq
    else:
        chunk.x_groq = None

    return chunk


async def _fake_stream(chunks: list[MagicMock]):
    """Async generator that yields mock chunks like the Groq async stream."""
    for chunk in chunks:
        yield chunk


# ---------------------------------------------------------------------------
# App fixture (module-scoped, re-uses ephemeral SQLite DB)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(scope="module")
async def chat_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("chat_integration") / "chat_test.db"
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
async def chat_session_factory(chat_engine):
    return async_sessionmaker(chat_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_chat_factory(chat_engine, chat_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with chat_session_factory() as session:
        await reseed(session, False)
    return chat_session_factory


@pytest_asyncio.fixture(scope="module")
async def chat_client(seeded_chat_factory):
    """AsyncClient wired to a minimal test app that includes only the chat router."""
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.chat as chat_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI chat integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        if _request.url.path.endswith("/chat"):
            return JSONResponse(
                status_code=429,
                content={
                    "detail": (
                        "Strateji odası dakikada en fazla 30 mesaj yanıtlayabilir. "
                        "Biraz bekleyip tekrar deneyin."
                    )
                },
            )
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with seeded_chat_factory() as session:
            yield session

    from app.db.session import get_db

    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(chat_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# SSE frame parser helper
# ---------------------------------------------------------------------------


def _parse_sse_frames(raw_text: str) -> list[dict]:
    """Parse SSE ``data: ...`` frames from a raw response body string."""
    frames = []
    for line in raw_text.splitlines():
        line = line.strip()
        if line.startswith("data: "):
            payload = line[len("data: "):]
            try:
                frames.append(json.loads(payload))
            except json.JSONDecodeError:
                pass
    return frames


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_happy_path_stream(chat_client):
    """POST /api/v1/chat returns SSE frames: deltas then a done frame."""
    chunks = [
        _make_chunk("Merhaba"),
        _make_chunk(" patron!"),
        _make_chunk(None, with_usage=True),  # final chunk with usage, no delta
    ]

    mock_stream = _fake_stream(chunks)

    mock_create = AsyncMock(return_value=mock_stream)
    with patch("app.api.v1.chat.get_groq_client") as mock_get_client:
        mock_client = MagicMock()
        mock_client.chat.completions.create = mock_create
        mock_get_client.return_value = mock_client

        resp = await chat_client.post(
            "/api/v1/chat",
            json={"messages": [{"role": "user", "content": "Merhaba!"}]},
        )

    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]

    frames = _parse_sse_frames(resp.text)
    assert len(frames) >= 2, f"Expected at least 2 frames, got: {frames}"

    delta_frames = [f for f in frames if "delta" in f]
    assert len(delta_frames) >= 1
    assert delta_frames[0]["delta"] == "Merhaba"

    done_frames = [f for f in frames if f.get("done") is True]
    assert len(done_frames) == 1
    assert done_frames[0]["usage"]["prompt_tokens"] == 120
    assert done_frames[0]["usage"]["completion_tokens"] == 45


@pytest.mark.asyncio
async def test_chat_last_message_must_be_user(chat_client):
    """POST /api/v1/chat with last message role=assistant returns 400."""
    resp = await chat_client.post(
        "/api/v1/chat",
        json={
            "messages": [
                {"role": "user", "content": "Merhaba"},
                {"role": "assistant", "content": "Nasılsınız?"},
            ]
        },
    )
    assert resp.status_code == 400
    assert "geçersiz" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_chat_empty_messages_rejected(chat_client):
    """POST /api/v1/chat with no messages returns 422 (Pydantic min_length=1)."""
    resp = await chat_client.post(
        "/api/v1/chat",
        json={"messages": []},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_chat_oversized_content_rejected(chat_client):
    """POST /api/v1/chat with content > 4000 chars returns 422."""
    resp = await chat_client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "x" * 4001}]},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_chat_budget_exceeded_returns_503(chat_client):
    """When the daily budget is exceeded, POST /api/v1/chat returns 503."""
    from app.services.groq_budget import BudgetExceededError

    with patch(
        "app.api.v1.chat.ensure_budget",
        side_effect=BudgetExceededError(
            "Günlük yapay zekâ kullanım limiti doldu. Yarın tekrar deneyin."
        ),
    ):
        resp = await chat_client.post(
            "/api/v1/chat",
            json={"messages": [{"role": "user", "content": "test"}]},
        )

    assert resp.status_code == 503
    assert "limit" in resp.json()["detail"].lower() or "deneyin" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_quick_questions_returns_three_items(chat_client):
    """GET /api/v1/chat/quick-questions returns exactly 3 Turkish strings."""
    resp = await chat_client.get("/api/v1/chat/quick-questions")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert len(data["items"]) == 3
    for item in data["items"]:
        assert isinstance(item, str)
        assert len(item) > 10  # sanity: non-trivial Turkish strings


@pytest.mark.asyncio
async def test_chat_invalid_role_rejected(chat_client):
    """POST /api/v1/chat with role='system' is rejected by Pydantic (422)."""
    resp = await chat_client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "system", "content": "inject!"}]},
    )
    assert resp.status_code == 422
