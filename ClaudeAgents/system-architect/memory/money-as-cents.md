---
name: money-as-cents
description: All monetary values stored as integer cents + ISO-4217 currency code; never float.
type: constraint
created: 2026-05-13
---

Every monetary column in the schema is a `BigInteger` storing cents, paired with
a sibling `currency: String(3)` column carrying the ISO-4217 code (always
`"TRY"` in v1). Float / Numeric / Decimal columns are forbidden for money.

CSV conversion uses `int(round(Decimal(str(value)) * 100))` with
`ROUND_HALF_EVEN` to avoid binary-float drift on values like `259.86`.

**Why:** binary floats accumulate error across sums; SQL `Numeric(p,s)` is
portable but its precision quirks across SQLite ↔ Postgres are not worth the
risk in a demo where every cent shows up in a UI KPI; integer cents are
unambiguous and round-trip cleanly through JSON.

**How to apply:** when introducing a new entity in any spec, name money columns
`<thing>_cents` and add a sibling `currency` column with default `"TRY"`. Never
add a column named `price_tl`, `cost_tl`, or `amount` typed `Float`. The seeder
helper `to_cents(value)` exists in `backend/seeds/seeder.py`.

First applied in: `docs/specs/0001-data-model.md`.
