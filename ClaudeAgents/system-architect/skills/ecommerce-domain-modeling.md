# Skill: E-Commerce Domain Modeling

A reference for how this project models core e-commerce concepts. Use when
producing data-model sections of a spec.

## Core entities

| Entity | Definition | Key invariants |
|--------|-----------|----------------|
| **Source** | A site/marketplace we collect from (Amazon, Trendyol, Hepsiburada…). | Has a unique slug; carries scraping config. |
| **Product** | A conceptual item (e.g. "Sony WH-1000XM5 headphones"). May span sources. | Identified by an internal `product_id`; external IDs are attributes. |
| **Listing** | A `Product` as it appears on one `Source` at a point in time. | Foreign keys to `Product` and `Source`; one active row per (product, source). |
| **SKU / Variant** | A buyable variant (color, size, capacity). | A `Product` has 1..N SKUs. Pricing is per SKU + Source. |
| **PricePoint** | A timestamped price observation for (SKU, Source). | Immutable; append-only; indexed by `observed_at`. |
| **Review** | A user review on a `Listing`. | Stored with raw text + extracted sentiment/topics from AI enrichment. |
| **InventorySignal** | "in stock / out of stock / low" for (SKU, Source) at a time. | Append-only; sourced from scraping or seller API. |
| **Seller** | The merchant offering a Listing (relevant on marketplaces). | Optional; not every Source has sellers. |

## Modeling principles

1. **Separate concept from observation.** `Product` is conceptual and stable;
   `Listing` is what we actually scraped and is per-source. This avoids
   cross-source data contamination.
2. **Append-only for time-series.** `PricePoint`, `InventorySignal`, `Review`
   are facts. Never overwrite — insert a new row. Compute "current" via window
   functions or a materialized view.
3. **Money is integer cents + ISO 4217 currency code.** Never float. Always
   carry the currency.
4. **External IDs are attributes, not primary keys.** Internal `id` is a
   UUID/bigint we own. External IDs (ASIN, EAN, MPN) are searchable fields.
5. **Time is UTC, stored as `timestamptz`.** Display time-zone is a frontend
   concern.

## Common decisions

- **Product matching across sources** is hard. Default: don't auto-merge. Each
  Source's Listings start as separate Products; the matching agent (later
  feature) links them.
- **Categories** are per-source raw categories + an internal normalized
  taxonomy. Don't conflate.
- **Reviews** are stored raw; AI enrichment (sentiment, topics) goes to a
  sibling table so we can re-enrich without losing the source data.
