# Skill: Scraping Playbook

How to build a scraper for this project. Every scraper follows this contract.

## Scraper contract

A scraper is a module under `app/scrapers/<source_slug>/` that exposes:

```python
# app/scrapers/<source>/__init__.py
async def discover(config: SourceConfig) -> AsyncIterator[ListingRef]:
    """Yield references to listings that exist on the source (search/sitemap/category)."""

async def fetch(ref: ListingRef, config: SourceConfig) -> RawPayload:
    """Fetch one listing's raw payload. Pure I/O — no parsing."""

def parse(payload: RawPayload) -> ParsedListing:
    """Pure transformation: raw → canonical. No I/O."""
```

`ListingRef`, `RawPayload`, `ParsedListing` are Pydantic models defined in
`app/schemas/scraping.py` and are shared across all sources.

## Mandatory behaviors

1. **Polite by default.**
   - Honor `robots.txt` (use `robotexclusionrulesparser` or equivalent).
   - Use the rate limit declared in `SourceConfig.requests_per_minute`.
   - Send a real `User-Agent` that identifies the project + contact email.

2. **Idempotent.**
   - Re-running over the same `ListingRef` must not create duplicates.
   - The pipeline UPSERTs on `(source_id, external_id)`.

3. **Resumable.**
   - State (which refs have been processed) lives in PostgreSQL, not in memory.
   - A killed/restarted job picks up where it left off.

4. **Dry-run capable.**
   - Every scraper accepts `dry_run=True`, which fetches + parses but does not write.
   - The dry-run output is logged structured for inspection.

5. **Raw before parsed.**
   - `fetch` stores the raw payload to object storage keyed by content hash.
   - `parse` reads from the stored payload, not from the live source.
   - Re-parsing after a parser fix doesn't require re-fetching.

6. **Parse errors are data, not exceptions.**
   - Unparseable payloads insert a row in `parse_errors` with the payload hash + error.
   - The job does not crash on a single bad page.

## Anti-bot resilience

- **Default:** straight `httpx` with rotating residential proxies.
- **JS-heavy sites:** `Playwright` with `stealth` plugin. Document why in `SourceConfig.notes`.
- **Aggressive blocking:** fall back to commercial scraping APIs (e.g. ScraperAPI, Bright Data). Wrap them behind the same scraper contract.
- Never disable TLS verification. Never store proxy credentials in code.

## Per-source config

`SourceConfig` is a row in PostgreSQL, not a constant in code:

```python
class SourceConfig(BaseModel):
    slug: str                          # "trendyol", "amazon-tr", ...
    base_url: HttpUrl
    requests_per_minute: int
    requires_js: bool
    politeness_policy: PolitenessPolicy
    proxy_pool: ProxyPool | None
    contact_email: EmailStr
    notes: str = ""
```

Operators can tune rate limits and rotate proxies without a deploy.

## Testing

- **Unit:** `parse()` is pure — golden-file tests with stored raw payloads.
- **Integration:** spin up a local HTTP fixture (or use `respx`) to simulate the source. Don't hit live sources in CI.
- **Smoke:** a tagged test that hits the real source, marked `@pytest.mark.live` and excluded from default runs.
