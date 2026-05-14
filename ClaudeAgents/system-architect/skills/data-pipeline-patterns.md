# Skill: Data Pipeline Patterns

Patterns for designing the ingest → normalize → enrich → serve pipeline.

## Pipeline stages

```
        ┌──────────┐     ┌──────────────┐     ┌────────────┐     ┌─────────┐
SOURCE →│  Fetch   │ →   │  Normalize   │ →   │  Enrich    │ →   │  Serve  │
        │ (raw)    │     │  (canonical) │     │  (AI/derived)│   │  (API)  │
        └──────────┘     └──────────────┘     └────────────┘     └─────────┘
             │                  │                    │
             ▼                  ▼                    ▼
        raw_html /          listings_*           reviews_summary,
        raw_json            price_points         category_normalized,
        (object store)      (PostgreSQL)         price_trends, etc.
```

## Stage rules

### 1. Fetch
- **Idempotent and resumable.** Re-running the same fetch should not re-do
  completed work. Track `fetched_at` per (source, key).
- **Store raw before parsing.** Save the raw HTML/JSON to object storage with
  a content hash. Parsing failures shouldn't lose the source data.
- **Respect the source.** Honor `robots.txt`, rate limits, and ToS. Each
  source has a `politeness_policy` in its config.

### 2. Normalize
- **No I/O to the source here.** Pure transformation from raw → canonical.
- **Schema validation at the boundary.** Pydantic models reject bad input
  loudly; bad rows go to a `parse_errors` table, not to silently dropped.
- **Idempotent UPSERT on natural keys.** Listings keyed on (source, external_id).

### 3. Enrich
- **Always async, never inline.** Enrichment (AI categorization, sentiment,
  embeddings) runs as a separate job, triggered by a domain event.
- **Cached by content hash.** If we've enriched this exact text before, reuse
  the result. Critical for cost control on LLM calls.
- **Versioned.** Every enrichment row stores `enricher_version`. Re-running a
  newer enricher inserts new rows; old ones are kept for audit.

### 4. Serve
- **Read models are denormalized.** The API serves from materialized views or
  query-optimized tables, not from the write-side schema.
- **Pagination is cursor-based.** Offset pagination breaks under high-write
  load (which we will have).

## Eventing

When a stage completes, emit a domain event (Redis pubsub or Celery task) so
downstream stages can react. Don't poll. Example:

- `listing.ingested` → triggers `enrich.categorize`, `enrich.embed`.
- `price_point.inserted` → triggers `alert.evaluate_thresholds`.

## Anti-patterns to reject in specs

- Doing LLM calls inside the scrape loop (slow, expensive, blocks retries).
- Mutating PricePoint rows ("update last price"). Always insert.
- Overwriting a Listing's raw fields. Keep a `raw_payload` JSONB column.
- "We'll add the schema migration later." Migrations ship with the spec.
