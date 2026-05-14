---
name: demo-date-rebase-pattern
description: Seeded time-series data is rebased to "today − Δ" so demo charts always look recent.
type: pattern
created: 2026-05-13
---

The seeder picks the maximum order_date in the source CSVs as the anchor,
computes `delta = today_utc - anchor` (in whole days), and adds the same
`delta` to every date/timestamp field across every entity that participates in
the time narrative (orders, deliveries, returns, reviews, product created_at).

**Why:** the demo runs against fixed seed data, but a portfolio reviewer
opening the dashboard expects "this week" charts to show actual recent
activity. Using a single shared delta preserves intra-row and cross-row
temporal relationships — `delivered_at` stays N days after `order_date`,
returns stay after orders, etc.

**Exception to the rule:** "observation snapshot" timestamps that mean
"recorded now" (e.g. `competitor_products.observed_at`) are set to the actual
current UTC time at seed, NOT rebased.

**How to apply:** every new spec that introduces seeded time-series data must
either (a) opt into the existing rebase by adding its date columns to the
seeder's rebase list, or (b) explicitly justify in the spec why a column is
exempted (anchor itself, "observed now" snapshots, etc.).

First applied in: `docs/specs/0001-data-model.md`.
