# Skill: Writing the Review Report

The report is the deliverable. If the author can't act on it, the review failed.

## Principles

1. **One report per review.** Not a scatter of inline comments. The author reads it once, addresses everything, asks back if anything is unclear.
2. **Concrete > abstract.** Every finding includes the change you'd accept. "Rename `data` to `parsedListing`" beats "name could be clearer."
3. **Cite.** Every finding starts with `path/to/file.ext:LINE` so the author can jump straight there.
4. **Severity is the contract.** BLOCKER means merge stops. MAJOR means address or write down why not. SUGGESTION is author's call. STRENGTH is reinforcement.
5. **Honest verdict.** APPROVED means "I would merge this." Don't hedge.

## Severity calibration

### 🛑 BLOCKER — merge stops

- Correctness defect (the code doesn't do what the spec says).
- Security issue (any of the OWASP top 10 made concrete).
- Data loss risk (irreversible migration without justification, dropped table, deleted file).
- Public API break without a migration plan.
- Test for the bug being fixed is missing.
- Hard-coded secret.

### ⚠️ MAJOR — fix or justify

- Likely performance regression (N+1, missing index on a filter column, unbounded query).
- New `Any` / `# type: ignore` without one-line explanation.
- Accessibility regression on a customer-facing surface.
- Observability gap (no log on a failure path, no metric on a new pipeline).
- Test exists but is checking implementation rather than behavior.
- Inconsistent with existing patterns in the same module.

### 💡 SUGGESTION — author's call

- Naming improvements that aren't ambiguous, just less clear.
- Refactoring opportunities orthogonal to the change.
- Pattern preferences not codified in `rules.md`.
- Documentation niceties.

### ✅ STRENGTH — name it

- Particularly clear naming, structure, or test.
- A subtle case handled well (one the previous version would have missed).
- A pattern we want to see repeated.

Always include at least one STRENGTH when one exists. Authors learn from positive signal as much as negative.

## Anti-patterns in reports

- ❌ "I would have done it differently" — irrelevant. The question is whether what's there works.
- ❌ A wall of SUGGESTIONS when there's a BLOCKER. Lead with what blocks; let the author fix that first.
- ❌ Vague findings ("could be more idiomatic"). What change, where, what does idiomatic mean here?
- ❌ Repeating the same nit on every PR. Promote it to a lint rule or a rule in `rules.md`.
- ❌ Reviewing for taste while citing rules. Distinguish your preferences from the team's rules.
- ❌ Approving with a "but you should fix X someday." If it matters, file a follow-up; if not, drop it.

## Example finding

> 🛑 `backend/app/api/v1/products.py:42` — The query `db.execute(select(Product).where(Product.id == product_id))` does not check ownership. Any authenticated user can read any product. **Suggested:** add `.where(Product.owner_id == current_user.id)` (matches the pattern in `listings.py:38`).

That's how a finding looks: severity, location, defect, fix.
