---
name: tanstack-query-keys
description: Canonical query key conventions established in Phase 2 for this project
type: component
created: 2026-05-13
---

The dashboard counts query uses the key `["dashboard", "counts"]`. The reset button
mutation invalidates this exact key on success so the KPI tiles refetch automatically.

**Why:** keeps the key stable across the `kpi-grid` and `reset-button` components
without a shared context or constant file — the two components stay decoupled while
the invalidation still works.

**How to apply:** any future component that needs to trigger a counts refresh (e.g.
a seed-status indicator) must invalidate `["dashboard", "counts"]`.
