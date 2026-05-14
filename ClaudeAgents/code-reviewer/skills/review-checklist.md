# Skill: Review Checklist

The pass I run on every change before writing the report. Skip items only when they truly don't apply (and say so in the report).

## Universal

- [ ] **Spec alignment.** Is there a spec? Does the change match it? Any silent deviations?
- [ ] **Diff scope.** Does the diff do only what the description says, or has unrelated cleanup snuck in?
- [ ] **Tests.** Are they present, meaningful, and likely to catch regressions? Or do they just lock in the current implementation?
- [ ] **Naming.** Do names tell the reader what / why? Any name that requires a comment to understand?
- [ ] **Dead code.** Anything reachable but unused? Unused imports, dead branches, half-finished hooks?
- [ ] **Comments.** Comments that explain *why*? Or noise that explains *what* the code already says? Drop the noise.
- [ ] **Type safety.** Any `Any`, `# type: ignore`, `as any`, `as unknown`? Justified?
- [ ] **Error paths.** Are errors caught at the right level? Are users shown actionable messages? Are errors logged with context?
- [ ] **Observability.** Logs at the right level? Structured? Traces for cross-service operations?
- [ ] **Configuration vs. code.** Anything hard-coded that should be config? Anything in config that's actually a code constant?

## Backend (Python / FastAPI)

- [ ] **Async correctness.** No blocking call (sync I/O, `time.sleep`, blocking SDK) inside an async function. No `await` missed on a coroutine.
- [ ] **DB sessions.** Session lifecycle scoped to the request / task; no leaks.
- [ ] **Migrations.** Present for any model change. Reversible (or justified as not). Safe under concurrent writes (e.g. `CREATE INDEX CONCURRENTLY` on large tables).
- [ ] **Queries.** No N+1. Eager loading where the route serializes a relationship. Indexes for any new filter/sort column.
- [ ] **Pydantic.** Input validation at the boundary, not after. No `Dict[str, Any]` in route signatures.
- [ ] **Money & time.** Cents + currency code. UTC + `timestamptz`.
- [ ] **Secrets.** No keys in code. No keys in logs. Read from `pydantic-settings`.
- [ ] **Scraper compliance.** Honors `robots.txt`, rate limit, dry-run flag, raw-payload-first.
- [ ] **AI calls.** Go through the shared client. Prompt caching set. Result caching keyed on (template_id, version, model, input hash). `max_tokens` reasonable.

## Frontend (Next.js / React)

- [ ] **RSC vs. client.** `"use client"` only where required.
- [ ] **Hooks.** No conditional hook calls. All dependencies declared. No stale closures.
- [ ] **Hydration.** No mismatch sources (`Date.now()`, `Math.random()`, locale-dependent formatters without `suppressHydrationWarning` or `useEffect`).
- [ ] **All four states present.** Empty, loading, success, error. Loading is a skeleton, not a spinner.
- [ ] **A11y.** Semantic HTML, labels on inputs, alt on images, keyboard reachable, visible focus, axe-clean.
- [ ] **Images.** `next/image` with width + height. Remote patterns configured.
- [ ] **Performance.** No accidental client-component-everything. Bundle size reasonable. Heavy components dynamic-imported.
- [ ] **Input handling.** `react-hook-form` + `zod`. Validation messages user-friendly. No raw HTML rendered.
- [ ] **API client usage.** Typed client. Errors caught and surfaced in the UI.

## Security

- [ ] **Input validation.** Every external input (HTTP body, query, scraped data) validated before use.
- [ ] **Authn/Authz.** Every endpoint has the right auth dependency. Authorization checked on the resource, not just on the route.
- [ ] **Injection.** No string-interpolated SQL. No shell calls built from user input.
- [ ] **SSRF.** URL fetchers (scrapers, image proxies) validate the target host against an allow-list.
- [ ] **Path traversal.** File path inputs sanitized; no `os.path.join(user_input)` without normalization.
- [ ] **XSS.** No `dangerouslySetInnerHTML` on untrusted content. Markdown rendered with a sanitizer.
- [ ] **Secrets.** No accidental commit. `.env`, key files in `.gitignore`.
- [ ] **Dependency hygiene.** No new package with known critical CVEs (`npm audit`, `pip-audit`).
