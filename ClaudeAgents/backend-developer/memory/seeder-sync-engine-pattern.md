---
name: seeder-sync-engine-pattern
description: Sync seeders called from async contexts must create their own sync engine; never call sync_session from a thread.
type: anti-pattern
created: 2026-05-13
---

Attempting to call `async_session.sync_session.execute(...)` from inside
`asyncio.to_thread(...)` raises `sqlalchemy.exc.MissingGreenlet` because the
underlying aiosqlite connection still belongs to the async event loop and
cannot be driven from a worker thread.

**Correct pattern:** the seeder's sync core creates a fresh **sync** SQLAlchemy
engine from the async URL (stripping `+aiosqlite` / `+asyncpg`), uses a plain
`sessionmaker`, and does all DB work there. The async wrapper extracts the URL
from the async engine and calls `asyncio.to_thread(_run_seed_sync, url, force)`.

    # In seeds/seeder.py
    async def reseed(async_session, force):
        url = str(async_session.get_bind().url).replace("+aiosqlite", "")
        counts = await asyncio.to_thread(_run_seed_sync, url, force)
        return DashboardCounts(**counts)

**Also:** `reseed` is itself `async`, so callers must `await reseed(...)` —
never `asyncio.to_thread(reseed, ...)` (that passes the coroutine object to the
thread without awaiting it, which silently does nothing).

**Why:** discovered during Phase 2 integration test setup.

**How to apply:** any future seeder or bulk-import job that needs to run from
an async context must follow this pattern — own sync engine, not borrowed async session.

First applied in: `backend/seeds/seeder.py` (Phase 2).
