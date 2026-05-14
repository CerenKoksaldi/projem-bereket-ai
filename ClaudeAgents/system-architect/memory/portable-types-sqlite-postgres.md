---
name: portable-types-sqlite-postgres
description: Schema must run on both SQLite (dev) and PostgreSQL (deploy); no dialect-specific column types.
type: constraint
created: 2026-05-13
---

The data model must work on SQLite (`aiosqlite` driver, used by `docker
compose up` for dev) and PostgreSQL (Railway, deploy). Dialect-specific types
are forbidden in models:

- ❌ `JSONB`, `ARRAY`, `CITEXT`, `INET`, `TSVECTOR` (Postgres-only).
- ❌ `UUID` as a native column type — use `String(36)` if a UUID is needed, or
  prefer `BigInteger` surrogate PKs (current default).
- ✅ `sa.JSON` — maps to `JSONB` on PG, `TEXT` on SQLite, transparently.
- ✅ `BigInteger`, `Integer`, `String(n)`, `Text`, `Boolean`, `Date`,
  `DateTime(timezone=True)`, `Float`.

**Why:** v1 has no Alembic; the schema is created via
`Base.metadata.create_all()`. If a column type fails on SQLite, dev is broken;
if it silently degrades on SQLite, prod and dev drift. Both are unacceptable.

**How to apply:** when you find yourself reaching for a Postgres-specific
type, either (a) use the portable equivalent above, or (b) write an ADR
proposing we drop SQLite from dev and require Postgres for everyone. Default
is (a).

First applied in: `docs/specs/0001-data-model.md`.
