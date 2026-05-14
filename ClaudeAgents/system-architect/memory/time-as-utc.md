---
name: time-as-utc
description: All timestamps stored as DateTime(tz=True) in UTC; bare dates use Date; CSV times are Europe/Istanbul.
type: constraint
created: 2026-05-13
---

Storage:
- Any column with a time-of-day component: `DateTime(timezone=True)`, value in
  UTC.
- Any column that is calendar-day-only in the source (e.g. `review.date`,
  `product.created_at`, `return.return_date`): `Date`. Don't promote to
  `DateTime` just to be consistent — the source has no time and inventing one
  is worse than honoring the type.

CSV ingestion:
- The legacy BereketAI CSVs were exported from a Turkish-locale machine. Bare
  ISO timestamps without offset are assumed to be `Europe/Istanbul` (UTC+3)
  local time and converted to UTC before insert.

**Why:** display-time-zone is a frontend concern; the API speaks UTC. Mixing
local-time and UTC at the storage layer is the single most common source of
"my chart is off by a day" bugs.

**How to apply:** when a new spec introduces a timestamp, declare it
`DateTime(timezone=True)` and document the input timezone assumption if the
data does not arrive in UTC. Never store naive `DateTime` in this project.

First applied in: `docs/specs/0001-data-model.md`.
