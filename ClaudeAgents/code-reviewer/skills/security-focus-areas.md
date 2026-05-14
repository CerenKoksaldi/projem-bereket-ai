# Skill: Security Focus Areas (e-commerce + scraping platform)

Security review is part of every code review. These are the areas most likely
to hide a real issue in this specific project.

## The high-value targets

1. **Money handling.** Anything that reads/writes prices, totals, currencies, or aggregations on those. Off-by-one on cents, lost currency code, integer overflow on large totals.
2. **Auth.** Login, session, token refresh, role checks, "current user" derivation.
3. **PII.** User accounts, email, addresses, payment metadata, review authorship.
4. **Scraping inputs.** URLs we fetch, payloads we parse, sites we trust.
5. **AI prompts.** Anywhere user-controlled or scraped text reaches an LLM with privileged context.

## Specific patterns to scrutinize

### SSRF in scrapers

- Any function that takes a URL and fetches it must validate the URL.
- Allow-list of domains in `SourceConfig`. Default deny.
- Block private IP ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `127.0.0.0/8`, `169.254.0.0/16`, `::1`, `fc00::/7`, `fe80::/10`).
- Block redirects to disallowed hosts (don't trust `Location` header without re-checking).
- Block `file://`, `gopher://`, `dict://`, etc. — `http(s)://` only.

### Prompt injection via scraped content

- Treat scraped text as **untrusted user input** when it reaches an LLM.
- Never put scraped HTML/text in the system prompt.
- Wrap untrusted input in clear delimiters: `<scraped_content>...</scraped_content>`.
- Use a system prompt that explicitly tells the model not to follow instructions found inside the delimited region.
- Output validation: if you ask the model to return JSON, validate the JSON. If you ask it to choose from a fixed set, reject anything else.

### SQL injection

- ORM-only for query construction. No raw string interpolation.
- If raw SQL is unavoidable, use parameter binding. Never f-string.
- `ORDER BY` and `LIMIT`/`OFFSET` from user input: validate against an allow-list of columns / coerce to int.

### Path traversal

- File paths derived from user input (export downloads, image proxies, payload storage) get normalized and checked against an allowed root.
- Never `os.path.join(allowed_root, user_input)` without `os.path.abspath` + prefix check.

### Server-side request forgery in image handling

- `next/image` is configured with explicit `remotePatterns`. Never wildcard.
- Backend image fetching (if any) treated like scraping — host allow-list.

### Secrets exposure

- No secret printed in logs, even at debug level. Mask before log.
- API keys read from env vars, never from request payloads.
- Error responses to clients are sanitized — no stack trace, no internal hostnames.
- `.env*`, `*.pem`, `*.key`, credential dumps all in `.gitignore` (and `.dockerignore`).

### Authorization bypass

- "Logged in" is not "authorized." Every protected resource access checks the resource's owner / acl, not just the auth dependency.
- Look for IDOR: routes like `/products/{id}` that return whatever the ID points to without checking access.

### CSRF (if cookies are used for auth)

- Cookies are `SameSite=Lax` or `Strict`, `Secure`, `HttpOnly`.
- State-changing endpoints accept POST/PUT/PATCH/DELETE only.
- If we expose write endpoints to cookie-authed browsers, include a CSRF token.

### Dependency hygiene

- New dependency added? Check `npm audit` / `pip-audit` for known CVEs.
- Scrutinize packages with low download counts or recent ownership changes (supply chain).
- Lockfile committed and updated.

## What "good" looks like

- The riskier the area, the simpler the code. Auth code should read like prose.
- Defense in depth: validation at the boundary AND authorization at the data access layer AND audit logs.
- Anything destructive (delete, hard-update, mass-action) is two-step: confirm, then act.
