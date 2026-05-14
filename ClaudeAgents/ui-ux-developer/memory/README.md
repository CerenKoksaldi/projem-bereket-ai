# ui-ux-developer — Memory

Persistent knowledge for the UI/UX Developer agent. Read on every invocation;
update when a durable lesson is learned.

## What goes here

- **Design tokens** for this project (color scale, typography, spacing) — stable, referenced across the UI.
- **Component decisions** ("use shadcn `DataTable`, extend with our `useTableFilters` hook").
- **Performance landmines** specific to this codebase ("`/products` page hydration drops if we don't memoize the filter row").
- **A11y patterns** for e-commerce that aren't obvious ("price changes after async refresh need `aria-live=polite`").
- **API quirks** the UI works around ("backend returns ISO strings for prices when null instead of `null` — coerce in the query select").
- **User preferences signaled by the human user** ("prefers utility-density UI over generous whitespace").

## What does NOT go here

- Current task state (lives in TodoWrite/plan).
- Easily re-derivable info (which file holds the button component — read the repo).
- Standard React/Next.js knowledge — training data.
- Decisions already captured in an ADR — link to the ADR.

## File layout

Each memory is its own `.md` file with frontmatter:

```markdown
---
name: short-kebab-case-slug
description: one-line summary used to decide relevance
type: design-token | component | perf | a11y | api-quirk | preference
created: YYYY-MM-DD
---

<body — the rule, then **Why:** and **How to apply:**>
```

This index lists all memories with a one-line hook.

## Index

- `tanstack-query-keys.md` — canonical query key `["dashboard","counts"]`; reset button invalidates it.
- `sse-streaming-pattern.md` — SSE over POST fetch pattern; buffer until `\n\n`; query key `["chat","quickQuestions"]`.
- `recharts-radialbar-data-prop.md` — RadialBar has no `data` prop; put data on RadialBarChart; use per-datum `fill` for track+value gauge pattern.
- `sse-streaming-pattern.md` — updated: recharts Tooltip custom component must use a narrow prop interface, not `TooltipProps<number,string>`, to avoid TS errors on `payload`.
