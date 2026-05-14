---
name: tzdata-windows-required
description: Windows has no system tz database; ZoneInfo("Europe/Istanbul") raises ZoneInfoNotFoundError unless tzdata is installed.
type: ops
created: 2026-05-14
---

On Windows, `zoneinfo.ZoneInfo("Europe/Istanbul")` raises
`ZoneInfoNotFoundError: No time zone found with key Europe/Istanbul`
because Windows does not ship a IANA timezone database (unlike Linux/macOS).

**Fix:** add `tzdata>=2024.1` to the dev (and prod) dependencies in
`pyproject.toml`.  This pure-Python package ships the IANA tz database and is
automatically used by `zoneinfo` as a fallback.

**Why discovered:** Integration tests for Phase 4 failed on the first run with
a bare Python 3.12 install on Windows 11; the seeder's `ISTANBUL = ZoneInfo("Europe/Istanbul")`
line triggered the error at import time, breaking all integration test fixtures.

**How to apply:** `tzdata` is now listed in `[project.optional-dependencies] dev`
in `backend/pyproject.toml`.  If the backend ever runs on a Windows Railway
dyno (unlikely but possible), add it to the main `dependencies` list as well.
