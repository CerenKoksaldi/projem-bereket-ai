# backend-developer — Memory

Persistent knowledge for the Backend Developer agent. Read on every invocation;
update when a durable lesson is learned.

## What goes here

- **Library choices** specific to this project ("retries via `tenacity`, not custom loops").
- **Source-specific scraping notes** ("Hepsiburada blocks datacenter IPs — use residential proxy pool").
- **Performance landmines** we've already paid to discover ("listings query needs `idx_listings_source_active`").
- **Operational quirks** ("Celery worker memory leaks on long-running scrapes — restart every N tasks").
- **Anti-patterns to avoid** that aren't obvious from code ("don't `await session.commit()` inside a for-loop over scraped rows").

## What does NOT go here

- Current task state (lives in TodoWrite/plan).
- Easily re-derivable info (file paths, project structure — read the repo).
- Things documented in code comments or ADRs — link, don't duplicate.
- Generic Python knowledge — that's training data, not memory.

## File layout

Each memory is its own `.md` file with frontmatter:

```markdown
---
name: short-kebab-case-slug
description: one-line summary used to decide relevance
type: library | source-quirk | perf | ops | anti-pattern
created: YYYY-MM-DD
---

<body — the rule, then **Why:** (often a past incident) and **How to apply:**>
```

This index lists all memories with a one-line hook.

## Index

- `sqlite-biginteger-pk-variant.md` — BigInteger PKs need `.with_variant(Integer, "sqlite")` or autoincrement breaks on SQLite pysqlite.
- `seeder-sync-engine-pattern.md` — Sync seeders must create their own sync engine; never use `async_session.sync_session` from a thread; never `to_thread(async_fn, ...)`.
- `seed-csv-encoding-utf8.md` — BereketAI export CSVs are UTF-8 (some with BOM), not cp1254; open with `utf-8-sig`.
- `groq-streaming-usage-in-final-chunk.md` — In Groq streaming, token usage is in `chunk.x_groq.usage` on the LAST chunk only; `chunk.usage` is None throughout.
- `tzdata-windows-required.md` — Windows has no system tz database; `ZoneInfo("Europe/Istanbul")` raises unless `tzdata` is installed; add to dev deps.
- `slowapi-budget-sse-pattern.md` — When a BudgetExceededError fires before streaming starts, return a StreamingResponse wrapping a one-shot async generator (not JSONResponse); this keeps the Content-Type consistent and avoids a 503 that breaks the frontend SSE reader.
