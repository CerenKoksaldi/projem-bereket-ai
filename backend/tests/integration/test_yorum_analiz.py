"""Integration tests for the per-product AI Yorum Özeti service & endpoint.

Covers:
  - analyze_chronic_issues returns insufficient_data when the window is sparse.
  - analyze_chronic_issues calls Groq once with review bodies present.
  - GET /reviews/product/{id}/ai-analysis sets a 5-minute Cache-Control header.

Uses the same SQLite/seeder fixture pattern as test_insight_engine.py.
"""

from __future__ import annotations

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
async def yorum_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("yorum_analiz") / "yorum_test.db"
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
async def yorum_session_factory(yorum_engine):
    return async_sessionmaker(yorum_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_yorum_factory(yorum_engine, yorum_session_factory):
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with yorum_session_factory() as session:
        await reseed(session, False)

    return yorum_session_factory


@pytest_asyncio.fixture(scope="module")
async def yorum_client(seeded_yorum_factory):
    from fastapi import FastAPI, Request
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.reviews as reviews_mod
    from app.db.session import get_db

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI Yorum Analiz integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    async def _get_test_db():
        async with seeded_yorum_factory() as session:
            yield session

    test_app.dependency_overrides[get_db] = _get_test_db
    test_app.include_router(reviews_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ---------------------------------------------------------------------------
# Service-level tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_analyze_returns_insufficient_data_when_few_reviews(
    seeded_yorum_factory,
):
    """A product with < 3 recent reviews returns insufficient_data, no AI call."""
    from app.db.models.review import Review
    from app.services.yorum_analiz import analyze_chronic_issues

    async with seeded_yorum_factory() as session:
        # Find a product that has reviews (any product id from the reviews table)
        any_product_id = (
            await session.execute(select(Review.product_id).limit(1))
        ).scalar_one()

        # Wipe all reviews for that product to force insufficient_data
        for r in (
            (await session.execute(select(Review).where(Review.product_id == any_product_id)))
            .scalars()
            .all()
        ):
            await session.delete(r)
        await session.commit()

        with patch(
            "app.services.yorum_analiz.get_groq_client",
        ) as mock_factory:
            result = await analyze_chronic_issues(
                session, product_id=int(any_product_id), profile_id=1
            )

        assert result.status == "insufficient_data"
        assert result.review_count == 0
        assert result.text is None
        # Most importantly: Groq must NOT have been called.
        mock_factory.assert_not_called()


@pytest.mark.asyncio
async def test_analyze_calls_groq_with_review_bodies_when_enough_data(
    seeded_yorum_factory,
):
    """A product with >= 3 recent reviews triggers exactly one Groq call."""
    import datetime as dt
    from datetime import UTC, datetime

    from app.db.models.review import Review
    from app.services.yorum_analiz import analyze_chronic_issues

    async with seeded_yorum_factory() as session:
        product_id = (
            await session.execute(select(Review.product_id).limit(1))
        ).scalar_one()

        # Refresh dates on at least 3 reviews so they fall inside the 30-day window
        rows = list(
            (
                await session.execute(
                    select(Review)
                    .where(Review.product_id == product_id)
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )
        today = datetime.now(UTC).date()
        for i, r in enumerate(rows):
            r.date = today - dt.timedelta(days=i)
        await session.commit()

        # Build a fake Groq completion (non-streaming)
        completion = MagicMock()
        completion.choices = [MagicMock()]
        completion.choices[0].message = MagicMock()
        completion.choices[0].message.content = (
            "Son 30 günde kargo şikayetleri öne çıkıyor. "
            "Paketlemeyi güçlendirmek bugün uygulanabilir tek aksiyon."
        )
        completion.usage = MagicMock()
        completion.usage.prompt_tokens = 120
        completion.usage.completion_tokens = 45

        mock_create = AsyncMock(return_value=completion)
        mock_client = MagicMock()
        mock_client.chat = MagicMock()
        mock_client.chat.completions = MagicMock()
        mock_client.chat.completions.create = mock_create

        with patch(
            "app.services.yorum_analiz.get_groq_client", return_value=mock_client
        ):
            with patch("app.services.yorum_analiz.ensure_budget", new_callable=AsyncMock):
                with patch("app.services.yorum_analiz.record_usage", new_callable=AsyncMock):
                    result = await analyze_chronic_issues(
                        session, product_id=int(product_id), profile_id=1
                    )

    assert result.status == "ok"
    assert result.review_count >= 3
    assert result.text is not None and "kargo" in result.text.lower()
    mock_create.assert_awaited_once()

    # Verify the Groq call carried our prompt (must include the product line)
    call_kwargs = mock_create.await_args.kwargs
    messages = call_kwargs["messages"]
    assert len(messages) == 1
    assert messages[0]["role"] == "user"
    assert "ÜRÜN:" in messages[0]["content"]


# ---------------------------------------------------------------------------
# Endpoint tests
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_endpoint_sets_cache_header(yorum_client, seeded_yorum_factory):
    """GET /api/v1/reviews/product/{id}/ai-analysis returns Cache-Control."""
    from app.db.models.review import Review

    async with seeded_yorum_factory() as session:
        product_id = int(
            (
                await session.execute(select(Review.product_id).limit(1))
            ).scalar_one()
        )

    # Patch the service to return a deterministic result and avoid Groq.
    with patch(
        "app.api.v1.reviews.analyze_chronic_issues",
        new_callable=AsyncMock,
    ) as mock_analyze:
        mock_analyze.return_value = MagicMock(
            model_dump=lambda **_: {
                "product_id": product_id,
                "status": "ok",
                "review_count": 5,
                "text": "Test özeti.",
                "complaint_counts": {},
            },
            product_id=product_id,
            status="ok",
            review_count=5,
            text="Test özeti.",
            complaint_counts={},
        )

        resp = await yorum_client.get(
            f"/api/v1/reviews/product/{product_id}/ai-analysis"
        )

    assert resp.status_code == 200, resp.text
    assert "Cache-Control" in resp.headers
    assert "max-age=300" in resp.headers["Cache-Control"]
