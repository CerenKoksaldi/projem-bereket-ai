import importlib

import structlog

from app.db.session import Base, _session_factory, get_engine

log = structlog.get_logger()


def _register_models() -> None:
    """Import every ORM model module so Base.metadata sees their table definitions.

    Using importlib instead of a bare ``import app.db.models`` silences the
    linter's "unused import" hint — the side-effect IS the point.
    """
    importlib.import_module("app.db.models")


async def init_models() -> None:
    """Create all tables on startup and auto-seed an empty database.

    For demo use only — production would use Alembic migrations.
    The seeder's own idempotency guard (skip-if-populated) makes this safe
    to call on every restart: it is a no-op when data already exists.
    """
    _register_models()

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    log.info("db.init_models.complete")

    # Deferred import: avoids a circular dependency at module-load time
    # (seeder imports SQLAlchemy models; models import Base from session).
    # ``seeds`` is on sys.path because the package is installed in editable
    # mode (pyproject.toml packages = ["app", "seeds"]) with the backend/
    # directory as the editable root — the IDE static resolver may not
    # follow the .pth file, but the runtime does.
    from seeds.seeder import reseed  # type: ignore[import-untyped]  # editable-install path

    async with _session_factory() as session:
        counts = await reseed(session, False)  # reseed is async; to_thread is inside it
    log.info("db.auto_seed.complete", **counts.model_dump())
