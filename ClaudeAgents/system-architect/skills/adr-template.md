# Skill: ADR Template

Architecture Decision Records live under `docs/adr/` with the filename pattern
`NNNN-<slug>.md` (4-digit sequence, kebab-case slug).

## Template

```markdown
# ADR-NNNN: <decision title>

- **Status:** proposed | accepted | superseded by ADR-XXXX
- **Date:** YYYY-MM-DD
- **Deciders:** system-architect, <human user>, <other agents consulted>

## Context

What's the situation that requires a decision? Include constraints, what we've
already tried or considered. 3–8 sentences. No solution yet.

## Decision

What did we decide? One paragraph. Be unambiguous — a developer should be able
to act on this without reading anything else.

## Consequences

- **Positive:** what we gain.
- **Negative:** what we give up.
- **Neutral:** what changes but is neither better nor worse.

## Alternatives considered

For each rejected alternative: one sentence on what it was, one on why we said no.

## References

- Related ADRs (especially any this supersedes or builds on).
- External docs, RFCs, blog posts that informed the decision.
```

## When to write an ADR

Write one when **any of these are true**:

- The decision is hard to reverse (changing primary DB, public API shape, auth model).
- The decision will surprise a future reader ("why didn't they just use X?").
- The decision was contested — two reasonable options existed.
- The decision was driven by a non-obvious constraint (legal, cost, vendor).

Do **not** write an ADR for routine choices (which test framework, which lint
config) — those go in the relevant developer agent's skills/.

## Lifecycle

- `proposed` — drafted, not yet approved by the human user.
- `accepted` — approved; team must follow it.
- `superseded by ADR-XXXX` — replaced; keep the file for history, do not delete.

Never edit an `accepted` ADR's Decision section. Write a superseding ADR instead.
