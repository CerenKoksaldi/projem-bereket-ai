"""Integration test configuration.

Creates an isolated SQLite database per test session, seeds it, and provides
an AsyncClient pre-wired to a FastAPI app that uses that database.

The key insight: we do NOT reload app modules. Instead we create a fresh
SQLAlchemy engine pointing at the temp DB, create tables on it directly,
and override the FastAPI dependency ``get_db`` to use a session from that
engine. This avoids all module-reload / cached-engine problems.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure backend root is on sys.path
_BACKEND_ROOT = Path(__file__).parent.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))


@pytest_asyncio.fixture(scope="module")
async def test_engine(tmp_path_factory):
    """Async SQLite engine pointing at a fresh temp file."""
    db_path = tmp_path_factory.mktemp("integration") / "test.db"
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )

    # Register all models with Base.metadata
    import app.db.models  # noqa: F401 — side-effect import

    from app.db.session import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture(scope="module")
async def test_session_factory(test_engine):
    """Session factory bound to the test engine."""
    return async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)


@pytest_asyncio.fixture(scope="module")
async def seeded_session_factory(test_engine, test_session_factory):
    """Run the seeder once against the test DB; return the session factory."""
    from seeds.seeder import reseed  # type: ignore[import-untyped]

    async with test_session_factory() as session:
        await reseed(session, False)  # reseed is async; it uses to_thread internally

    return test_session_factory


@pytest_asyncio.fixture(scope="module")
async def client(seeded_session_factory):
    """AsyncClient wired to the FastAPI app with get_db overridden to use the test DB."""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import JSONResponse
    from fastapi import Request
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address

    import app.api.v1.products as prod_mod
    import app.api.v1.orders as ord_mod
    import app.api.v1.returns as ret_mod
    import app.api.v1.reviews as rev_mod
    import app.api.v1.competitors as comp_mod
    import app.api.v1.dashboard as dash_mod
    import app.api.v1.demo as demo_mod

    limiter = Limiter(key_func=get_remote_address)
    test_app = FastAPI(title="BereketAI integration test")
    test_app.state.limiter = limiter

    async def _rate_handler(_request: Request, exc: RateLimitExceeded) -> JSONResponse:
        return JSONResponse(status_code=429, content={"detail": str(exc.detail)})

    test_app.add_exception_handler(RateLimitExceeded, _rate_handler)  # type: ignore[arg-type]
    test_app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
    )

    # Override get_db to yield sessions from our test engine
    async def _get_test_db():
        async with seeded_session_factory() as session:
            yield session

    from app.db.session import get_db
    test_app.dependency_overrides[get_db] = _get_test_db

    test_app.include_router(prod_mod.router, prefix="/api/v1")
    test_app.include_router(ord_mod.router, prefix="/api/v1")
    test_app.include_router(ret_mod.router, prefix="/api/v1")
    test_app.include_router(rev_mod.router, prefix="/api/v1")
    test_app.include_router(comp_mod.router, prefix="/api/v1")
    test_app.include_router(dash_mod.router, prefix="/api/v1")
    test_app.include_router(demo_mod.router, prefix="/api/v1")

    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
