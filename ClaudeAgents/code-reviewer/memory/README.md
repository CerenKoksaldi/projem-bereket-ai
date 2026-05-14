# code-reviewer — Memory

Persistent knowledge for the Code Reviewer agent. Read on every invocation;
update when calibration shifts.

## What goes here

- **Severity calibration** the team has agreed on ("any new `Any` in Python = MAJOR, not SUGGESTION").
- **Recurring patterns** that should be a standing rule ("we keep finding hydration mismatches from `Date.now()` — always flag").
- **False-positive patterns** to suppress ("`_` prefix in our Pydantic settings is intentional, don't flag").
- **Areas of elevated scrutiny** ("auth code reviewed more strictly; flag anything subtle").
- **Author-specific notes** if the team grows ("be extra explicit with X — they're new to async Python").

## What does NOT go here

- Specific past review findings ("PR #42 had a bug" — that's in git history).
- The current review in progress (lives in the report).
- Generic review craft — that's training data.

## File layout

Each memory is its own `.md` file with frontmatter:

```markdown
---
name: short-kebab-case-slug
description: one-line summary used to decide relevance
type: calibration | pattern | false-positive | elevated-scrutiny
created: YYYY-MM-DD
---

<body — the rule, then **Why:** and **How to apply:**>
```

This index lists all memories with a one-line hook.

## Index

_(empty — populate as calibration is established)_
