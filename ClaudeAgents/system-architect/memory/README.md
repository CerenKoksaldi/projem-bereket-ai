# system-architect — Memory

Persistent knowledge for the System Architect agent. Read on every invocation;
update when a durable decision is made.

## What goes here

- **Domain decisions** — e-commerce modeling choices that should not be
  re-litigated every feature (e.g. "SKU vs. Product separation", "money stored
  as integer cents with currency code").
- **Cross-cutting constraints** — non-negotiable platform rules that affect
  every spec ("PostgreSQL only", "no PII in logs", "every scraper exposes a
  dry-run mode").
- **Recurring patterns** — solutions we've adopted that should be reused
  ("idempotency via natural key + UPSERT", "AI enrichment runs async after
  ingest, never inline").
- **Stakeholder preferences** — what the human user has signaled they value
  ("prefers fewer services over more", "wants every feature behind a flag").

## What does NOT go here

- Current task state, in-flight specs (those live in `docs/specs/` and PRs).
- Implementation detail (lives in code).
- Architectural decisions with a written ADR — link to the ADR instead, don't duplicate.

## File layout

Each memory is its own `.md` file with frontmatter:

```markdown
---
name: short-kebab-case-slug
description: one-line summary used to decide relevance
type: domain | constraint | pattern | preference
created: YYYY-MM-DD
---

<body — the rule/decision, then **Why:** and **How to apply:**>
```

This index lists all memories with a one-line hook. Keep entries to one line.

## Index

- [money-as-cents](./money-as-cents.md) — constraint — Money is `BigInteger` cents + `String(3)` currency; never float.
- [time-as-utc](./time-as-utc.md) — constraint — Timestamps are `DateTime(tz=True)` in UTC; CSV times treated as Europe/Istanbul.
- [portable-types-sqlite-postgres](./portable-types-sqlite-postgres.md) — constraint — Schema must run on SQLite and PG; no JSONB/ARRAY/UUID native types.
- [turkish-statuses-as-strings](./turkish-statuses-as-strings.md) — domain — Turkish status/sentiment/reason columns are `String(n)` literals, not SQL/Python Enum.
- [demo-date-rebase-pattern](./demo-date-rebase-pattern.md) — pattern — Seeded dates rebased by a single shared delta so the demo always looks "this week."
- [groq-llm-stack](./groq-llm-stack.md) — constraint — All LLM calls go through Groq (`llama-3.3-70b-versatile`); no Anthropic, no prompt caching, no tool calls in v1.
