---
name: sqlite-biginteger-pk-variant
description: BigInteger PK columns must use with_variant(Integer, "sqlite") for SQLite autoincrement to work.
type: perf
created: 2026-05-13
---

SQLite's ROWID-based autoincrement only activates when the primary key column
has INTEGER affinity. `sa.BigInteger` maps to `BIGINT` in SQLite DDL, which
has NUMERIC affinity — autoincrement silently breaks and inserts fail with
`NOT NULL constraint failed: <table>.id`.

Fix: define a module-level type alias in `session.py`:

    BigIntPK = BigInteger().with_variant(Integer(), "sqlite")

Use `BigIntPK` (not `sa.BigInteger`) for every surrogate PK column.
On PostgreSQL, `BigInteger` is used unchanged; on SQLite, `Integer` is used.

**Why:** discovered when integration tests hit pysqlite (sync engine) during seeding.
The aiosqlite path happened to work due to driver-level differences but pysqlite
exposed the affinity bug immediately.

**How to apply:** any new model that adds an autoincrement PK must import and
use `BigIntPK` from `app.db.session`. The variant is already defined there.

First applied in: `backend/app/db/models/` (all five entity models, Phase 2).
