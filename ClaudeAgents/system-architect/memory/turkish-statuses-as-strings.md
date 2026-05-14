---
name: turkish-statuses-as-strings
description: Domain status/enum-like columns stored as String(n) literals, not SQL ENUM or Python Enum.
type: domain
created: 2026-05-13
---

Columns that hold a small set of human-meaningful Turkish labels — order
`status` (`teslim edildi`, `kargoda`, …), return `reason_code`
(`hasarlı_kargo`, `beklentiyi_karşılamadı`, …), review `sentiment` (`pozitif`,
`negatif`, `nötr`), etc. — are stored as `String(n)` with the literal value,
**not** as a SQL `ENUM` and not as a Python `Enum` mapped via SQLAlchemy.

**Why:**
1. The Turkish frontend displays the value directly with no mapping layer.
2. Adding a new status from a re-exported CSV becomes a non-event — no
   migration, no enum-definition update.
3. SQLAlchemy `Enum` on SQLite is a CHECK constraint that drifts from
   Postgres' native `ENUM` type; we already constrain ourselves to portable
   types (see `portable-types-sqlite-postgres`).
4. The "validate the value is one of N options" job, if ever needed, belongs
   to the Pydantic schema at the API boundary — not the database.

**How to apply:** when a spec introduces a new categorical column, default to
`String(n)`. Reach for `Enum` only if the values are language-neutral
identifiers (e.g. ISO country codes, internal state-machine names like
`pending`/`active`/`closed`) AND there is a strong reason to enforce the set
at the DB layer.

First applied in: `docs/specs/0001-data-model.md`.
