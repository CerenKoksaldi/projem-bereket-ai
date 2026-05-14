# Spec: 0001 — Data Model & Seeding (Phase 2)

- **Status:** DRAFT — awaiting user approval
- **Owner:** system-architect
- **Date:** 2026-05-13
- **Implementors:** `backend-developer` (steps 1–6), `ui-ux-developer` (step 7)
- **Supersedes:** none

## Goal

Land a portable, demo-ready relational schema in SQLite (dev) / PostgreSQL (deploy) with five entities — `Product`, `Order`, `OrderItem`, `Return`, `Review`, `CompetitorProduct` — populated from the five legacy BereketAI CSVs via an idempotent seeder that rebases all dates to "today − Δ" so the UI charts always look recent. Expose read-only paginated list endpoints, a `dashboard/counts` aggregate endpoint, and a rate-limited `demo/reset` endpoint, sufficient to power the Ana Panel placeholder screen at the close of Phase 2.

## Non-goals

- **No Alembic / migrations.** Schema is applied via `Base.metadata.create_all()` on startup (already wired in `backend/app/db/init.py` from Phase 1). Schema evolution in v1 means "drop & re-seed."
- **No write endpoints** for any entity. Only `GET` lists and the `demo/reset` POST. CRUD for products/orders/etc. is out of scope (those modules are stubbed as "Yakında").
- **No `Tenant` or `User` table.** Single fake tenant; the demo customer identity in CSVs is preserved only as a free-text `customer_id` / `customer_email` on `orders` (not normalized into a `Customer` table — see Open Question 3).
- **No AI enrichment side-tables in this phase.** Sentiments and reasons come straight from the CSV columns. Future phases may add `review_enrichment`, `competitor_match` etc.
- **No cursor pagination.** Demo traffic is small; offset+limit is sufficient and matches the frontend's TanStack Query patterns. (We accept the principle from the data-pipeline skill that cursor would be preferred under load; we explicitly waive it for the demo.)
- **No real-time price history.** `CompetitorProduct.price_cents` is a single snapshot; we do not maintain an append-only `PricePoint` table in v1. Documented for future readers.
- **No scraping.** All competitor data is seeded from `competitor_products.csv`.

## Modules affected

| Module | Change | Summary |
|---|---|---|
| `backend/app/db/models/product.py` | new | `Product` SQLAlchemy model. |
| `backend/app/db/models/order.py` | new | `Order` + `OrderItem` models in one file (1:N tightly coupled aggregate). |
| `backend/app/db/models/return_item.py` | new | `Return` model (filename `return_item.py` because `return.py` is a Python keyword collision risk for imports). |
| `backend/app/db/models/review.py` | new | `Review` model. |
| `backend/app/db/models/competitor_product.py` | new | `CompetitorProduct` model (no FK to `Product` — see modeling note). |
| `backend/app/db/models/__init__.py` | modified | Re-export all models so `Base.metadata.create_all()` sees them. |
| `backend/app/db/init.py` | modified (one line) | Import `app.db.models` before `create_all` so registry is populated. |
| `backend/app/schemas/product.py` | new | `ProductRead`, `ProductList`. |
| `backend/app/schemas/order.py` | new | `OrderRead`, `OrderItemRead`, `OrderList`. |
| `backend/app/schemas/return_item.py` | new | `ReturnRead`, `ReturnList`. |
| `backend/app/schemas/review.py` | new | `ReviewRead`, `ReviewList`. |
| `backend/app/schemas/competitor_product.py` | new | `CompetitorProductRead`, `CompetitorProductList`. |
| `backend/app/schemas/dashboard.py` | new | `DashboardCounts`. |
| `backend/seeds/seed_data/*.csv` | new (copy) | Five CSVs copied from `C:\Users\ceren\BereketAI\exports\`. Verbatim. |
| `backend/seeds/seeder.py` | new | Idempotent seeder with date rebase + CLI entrypoint. |
| `backend/app/api/v1/products.py` | new | `GET /api/v1/products`. |
| `backend/app/api/v1/orders.py` | new | `GET /api/v1/orders`. |
| `backend/app/api/v1/returns.py` | new | `GET /api/v1/returns`. |
| `backend/app/api/v1/reviews.py` | new | `GET /api/v1/reviews`. |
| `backend/app/api/v1/competitors.py` | new | `GET /api/v1/competitors`. Phase-2 simple list; Phase-5 will extend with `?product_id=` matching. |
| `backend/app/api/v1/dashboard.py` | new | `GET /api/v1/dashboard/counts`. Phase 4 will extend this file with the real dashboard endpoint. |
| `backend/app/api/v1/demo.py` | new | `POST /api/v1/demo/reset`, rate-limited 1/min. |
| `backend/app/main.py` | modified | Mount the seven new routers under `/api/v1`. |
| `frontend/src/app/uygulama/page.tsx` | modified | Replace Phase-1 placeholder with six KPI tiles fed by `/dashboard/counts` + a "Demo verisini sıfırla" button calling `/demo/reset`. |
| `frontend/src/lib/api/*.ts` | new | Thin typed wrappers for the six endpoints. |

## Cross-cutting constraints (apply to every entity below)

1. **Portability.** All column types use the portable SQLAlchemy 2.x type spectrum — no `JSONB`, no `ARRAY`, no `CITEXT`. Where JSON is needed, use `sa.JSON` (transparently `JSONB` on PG, `TEXT` on SQLite). Where decimal precision matters (money), we sidestep `Numeric` portability quirks by storing **integer cents** plus an ISO-4217 currency column.
2. **Money.** Every monetary field is stored as `BigInteger` cents (e.g. `259.86 TL → 25986`) plus a sibling `currency: str(3)` always equal to `"TRY"` in v1. Conversion in the seeder: `int(round(Decimal(str(value)) * 100))` using `ROUND_HALF_EVEN`. Never `float`.
3. **Time.** All timestamps are `DateTime(timezone=True)`, stored as UTC. CSV timestamps are bare ISO strings with no offset; **the seeder treats them as `Europe/Istanbul` (UTC+3) local time and converts to UTC** before insert. Bare date columns (`return_date`, `review.date`, `product.created_at`) are stored as `Date`, not `DateTime`, since the source has no time component.
4. **IDs.**
   - Internal surrogate primary key on every table: `id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)`.
   - The CSV's natural keys (`product_id` = "MUM-001", `order_id` = "ORD-…", `return_id`, `review_id`) are kept as `external_id` (or `code` for `Product`) — `String(32)`, `unique=True`, `index=True`. This matches the skill's rule: external IDs are attributes, not PKs.
5. **Pipe-separated lists** in CSV (`materials`, `seo_keywords`, `images`, `tags`) become `JSON` columns containing a list of trimmed strings.
6. **Booleans** in CSV are the literal strings `"True"` / `"False"` — parse case-insensitively to Python `bool`. Empty cells become `None` (or default `False` where the column is `NOT NULL`).
7. **Turkish enum-like values** (`order.status`, `return.reason_code`, `return.refund_status`, `return.customer_sentiment`, `review.sentiment`) are stored as `String(32)` — **not as `Enum`** — to avoid coupling the schema to Turkish-locale string literals and to dodge SQLAlchemy/SQLite enum portability gotchas. The frontend renders them directly. See Open Question 2.
8. **Append-only principle (future-facing).** No entity in this phase mutates after insert. Even `Order.status` is a snapshot of the CSV value, not a state machine. If Phase 6+ needs to track status changes we will introduce an `OrderStatusEvent` append-only table; we do not pre-build it.
9. **Naming.** Table names are snake_case plural (`products`, `orders`, `order_items`, `returns`, `reviews`, `competitor_products`). Note `returns` is **not** a reserved word in PG or SQLite.

## Data model

### 4.1 `products`

Domain: a single SKU offered by the demo merchant (Huzur Atölyesi). Phase-2 simplification: `Product == SKU`; we do not separate `Product` from `Listing` (the skill's recommended split) because the demo has one source and no marketplace listings.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | Surrogate. |
| `code` | `String(32)` | no | — | CSV `product_id` ("MUM-001"). Unique, indexed. |
| `name` | `String(255)` | no | — | |
| `category` | `String(64)` | no | — | Indexed (filter). |
| `subcategory` | `String(64)` | yes | — | |
| `scent` | `String(64)` | yes | — | |
| `burn_time_hours` | `Integer` | yes | — | |
| `weight_grams` | `Integer` | yes | — | |
| `price_cents` | `BigInteger` | no | — | TRY cents. |
| `cost_cents` | `BigInteger` | no | — | TRY cents. Used by Phase 4 Bereket Skoru. |
| `currency` | `String(3)` | no | `"TRY"` | |
| `stock_quantity` | `Integer` | no | `0` | |
| `materials` | `JSON` (list[str]) | no | `[]` | Parsed from pipe-separated. |
| `is_vegan` | `Boolean` | no | `False` | |
| `is_handmade` | `Boolean` | no | `False` | |
| `short_description` | `String(512)` | yes | — | |
| `long_description` | `Text` | yes | — | |
| `seo_keywords` | `JSON` (list[str]) | no | `[]` | |
| `images` | `JSON` (list[str]) | no | `[]` | Filenames only — no upload in v1. |
| `rating_avg` | `Float` | yes | — | Denormalized from `reviews.csv`; kept as-is per CSV (don't recompute). |
| `rating_count` | `Integer` | no | `0` | Same. |
| `created_at` | `Date` | no | — | CSV "2024-01-10" (date only). |
| `is_active` | `Boolean` | no | `True` | Indexed (filter). |
| `is_bestseller` | `Boolean` | no | `False` | |
| `tags` | `JSON` (list[str]) | no | `[]` | |
| `dimensions_diameter_cm` | `Integer` | yes | — | CSV `dimensions_cm.diameter`. |
| `dimensions_height_cm` | `Integer` | yes | — | CSV `dimensions_cm.height`. |

**Indexes:** `ix_products_code` (unique), `ix_products_category`, `ix_products_is_active`, `ix_products_is_bestseller`.

**Relationships:** none outbound; inbound from `order_items.product_id`, `returns.product_id`, `reviews.product_id` (all FKs to `products.id`).

**CSV → DB mapping:**

| CSV column | DB column | Transformation |
|---|---|---|
| `product_id` | `code` | strip |
| `name`, `category`, `subcategory`, `scent` | same | strip; empty → `NULL` for nullable |
| `burn_time_hours`, `weight_grams` | same | `int(...)` |
| `price_tl` | `price_cents` | `to_cents(value)` (see §3 above) |
| `cost_tl` | `cost_cents` | same |
| `stock_quantity` | same | `int(...)` |
| `materials` | `materials` | `split("|")` → `[s.strip() for s in parts if s.strip()]` |
| `is_vegan`, `is_handmade`, `is_active`, `is_bestseller` | same | `value.strip().lower() == "true"` |
| `short_description`, `long_description` | same | strip; empty → `NULL` |
| `seo_keywords`, `images`, `tags` | same | pipe-split (same as `materials`) |
| `rating_avg` | same | `float(...)`; empty → `NULL` |
| `rating_count` | same | `int(...)` |
| `created_at` | `created_at` | `date.fromisoformat(value)`; **then rebased** (see seeder §5) |
| `dimensions_cm.diameter`, `dimensions_cm.height` | `dimensions_diameter_cm`, `dimensions_height_cm` | `int(...)` |
| (none) | `currency` | constant `"TRY"` |

---

### 4.2 `orders` + `order_items`

Domain: a customer purchase event (`Order`) and its line items (`OrderItem`). The CSV is line-item-level (1068 rows ≈ one row per item, ~600–700 unique `order_id`s); the seeder must collapse it into the two-table aggregate.

#### `orders`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | |
| `external_id` | `String(32)` | no | — | CSV `order_id`. Unique, indexed. |
| `customer_id` | `String(32)` | no | — | CSV `customer_id` ("USR-0129"). Indexed (analytics group-by). Not an FK — no `customers` table in v1. |
| `customer_email` | `String(255)` | no | — | |
| `order_date` | `DateTime(tz=True)` | no | — | UTC. Indexed (sort + filter). |
| `status` | `String(32)` | no | — | Turkish literal: `teslim edildi`, `kargoda`, `hazırlanıyor`, `iptal edildi`, etc. Indexed. |
| `subtotal_cents` | `BigInteger` | no | — | |
| `shipping_fee_cents` | `BigInteger` | no | `0` | |
| `discount_code` | `String(64)` | yes | — | |
| `discount_amount_cents` | `BigInteger` | no | `0` | |
| `total_cents` | `BigInteger` | no | — | |
| `currency` | `String(3)` | no | `"TRY"` | |
| `payment_method` | `String(64)` | yes | — | Turkish: `kredi kartı`, `kapıda ödeme`, … |
| `cargo_company` | `String(64)` | yes | — | |
| `tracking_number` | `String(64)` | yes | — | |
| `delivered_at` | `DateTime(tz=True)` | yes | — | UTC. |
| `shipping_city` | `String(64)` | yes | — | CSV `shipping_address_city`. |
| `shipping_district` | `String(64)` | yes | — | CSV `shipping_address_district`. |

**Indexes:** `ix_orders_external_id` (unique), `ix_orders_customer_id`, `ix_orders_order_date`, `ix_orders_status`.

**Relationships:** `items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")`.

#### `order_items`

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | |
| `order_id` | `BigInteger` FK → `orders.id` | no | — | Indexed. `ON DELETE CASCADE`. |
| `product_id` | `BigInteger` FK → `products.id` | no | — | Indexed. Resolved via `code` lookup at seed time. |
| `product_name_snapshot` | `String(255)` | no | — | CSV `item_product_name` — denormalized snapshot so historical orders survive product renames. |
| `quantity` | `Integer` | no | — | |
| `unit_price_cents` | `BigInteger` | no | — | |
| `discount_cents` | `BigInteger` | no | `0` | |
| `subtotal_cents` | `BigInteger` | no | — | |
| `currency` | `String(3)` | no | `"TRY"` | |

**Indexes:** `ix_order_items_order_id`, `ix_order_items_product_id`.

**CSV → DB mapping (collapsing the line-item file):**

The seeder groups CSV rows by `order_id`. The order-level columns (`customer_id` through `shipping_address_district`) **must be identical for every row sharing an order_id** — the seeder asserts this and logs a `parse_error` line if a mismatch is found (the row is still inserted; the first occurrence wins). For each group:

1. Build one `Order` row from the first occurrence's order-level columns.
2. Build one `OrderItem` row per CSV row from the `item_*` columns.

| CSV column | DB column | Transformation |
|---|---|---|
| `order_id` | `orders.external_id` | strip |
| `customer_id`, `customer_email` | same on `orders` | strip |
| `order_date` | `orders.order_date` | parse ISO local → UTC (Europe/Istanbul) → rebase |
| `status` | `orders.status` | strip |
| `subtotal_tl`, `shipping_fee_tl`, `discount_amount_tl`, `total_tl` | `*_cents` on `orders` | `to_cents` |
| `discount_code` | same | strip; empty → `NULL` |
| `payment_method`, `cargo_company`, `tracking_number` | same | strip; empty → `NULL` |
| `delivered_at` | same | parse → UTC → rebase; empty → `NULL` |
| `shipping_address_city`, `shipping_address_district` | `shipping_city`, `shipping_district` | strip |
| `item_product_id` | `order_items.product_id` | resolve `products.code` → `products.id`. If unresolved, **abort with a clear error** (data integrity bug). |
| `item_product_name` | `order_items.product_name_snapshot` | strip |
| `item_quantity` | `order_items.quantity` | `int(...)` |
| `item_unit_price_tl`, `item_discount_tl`, `item_subtotal_tl` | `*_cents` on `order_items` | `to_cents` |

---

### 4.3 `returns`

Domain: a customer return event tied to a single product within an order. (Multi-product returns within one order are represented as multiple rows in the CSV; we preserve that 1:1 row mapping.)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | |
| `external_id` | `String(32)` | no | — | CSV `return_id`. Unique, indexed. |
| `order_id` | `BigInteger` FK → `orders.id` | no | — | Indexed. |
| `product_id` | `BigInteger` FK → `products.id` | no | — | Indexed. |
| `customer_id` | `String(32)` | no | — | Indexed. Not an FK. |
| `return_date` | `Date` | no | — | Indexed. |
| `reason_code` | `String(32)` | no | — | Turkish literal: `hasarlı_kargo`, `beklentiyi_karşılamadı`, `yanlış_ürün`, … Indexed. |
| `reason_detail` | `Text` | yes | — | Free-text customer note. |
| `quantity_returned` | `Integer` | no | — | |
| `refund_amount_cents` | `BigInteger` | no | — | |
| `currency` | `String(3)` | no | `"TRY"` | |
| `refund_method` | `String(32)` | yes | — | `mağaza_kredisi`, `banka_havalesi`, … |
| `refund_status` | `String(32)` | no | — | `tamamlandı`, `beklemede`, `reddedildi`. Indexed. |
| `customer_sentiment` | `String(16)` | no | — | `nötr`, `anlayışlı`, `kırgın`. Indexed. |
| `resolved_at` | `Date` | yes | — | |

**Indexes:** `ix_returns_external_id` (unique), `ix_returns_order_id`, `ix_returns_product_id`, `ix_returns_customer_id`, `ix_returns_return_date`, `ix_returns_reason_code`, `ix_returns_refund_status`, `ix_returns_customer_sentiment`.

**CSV → DB mapping:** straight per-column with FK resolution (`order_id` and `product_id` via lookup), `refund_amount_tl → refund_amount_cents`, dates rebased. Empty `resolved_at` → `NULL`.

---

### 4.4 `reviews`

Domain: a product review with an upstream-extracted sentiment label. Per the e-commerce skill, AI enrichment should live in a sibling table — but the CSV already contains pre-extracted `sentiment`, and there is no plan in Phase 2 to re-enrich. We store `sentiment` directly on `reviews` and note that re-enrichment, if introduced later, will require a sibling `review_enrichment` table (see Open Question 4).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | |
| `external_id` | `String(32)` | no | — | CSV `review_id`. Unique, indexed. |
| `product_id` | `BigInteger` FK → `products.id` | no | — | Indexed. |
| `customer_id` | `String(32)` | no | — | |
| `customer_name` | `String(128)` | no | — | Display name, e.g. "Müşteri 205". |
| `rating` | `Integer` | no | — | 1–5. **Check constraint** `rating BETWEEN 1 AND 5`. Indexed. |
| `title` | `String(255)` | yes | — | |
| `body` | `Text` | no | — | |
| `sentiment` | `String(16)` | no | — | `pozitif`, `negatif`, `nötr`. Indexed. |
| `verified_purchase` | `Boolean` | no | `False` | |
| `helpful_votes` | `Integer` | no | `0` | |
| `date` | `Date` | no | — | Indexed (sort). |
| `reply_from_seller` | `Text` | yes | — | Empty in seed; included for future use. |

**Indexes:** `ix_reviews_external_id` (unique), `ix_reviews_product_id`, `ix_reviews_rating`, `ix_reviews_sentiment`, `ix_reviews_date`.

**CSV → DB mapping:** straight per-column, FK resolution on `product_id`, dates rebased, booleans parsed.

---

### 4.5 `competitor_products`

Domain: an observed competitor listing scraped (in v1, *seeded*) from another marketplace. Per the e-commerce skill, conceptually this is a `Listing` not a `Product`. We name it `CompetitorProduct` to match the CSV and the Rakip Radarı (Phase 5) module's vocabulary, but the table behaves like a listing — there is no FK to our internal `products`. Phase 5 will introduce a separate (probably AI-driven) `competitor_match` join.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| `id` | `BigInteger` PK | no | autoincrement | |
| `source_site` | `String(64)` | no | — | CSV `source_site` ("rakip1.com"). Indexed. |
| `product_name` | `String(255)` | no | — | |
| `price_cents` | `BigInteger` | no | — | TRY cents. |
| `currency` | `String(3)` | no | `"TRY"` | |
| `description` | `Text` | yes | — | |
| `scent` | `String(64)` | yes | — | Indexed (matching key). |
| `materials` | `JSON` (list[str]) | no | `[]` | |
| `rating_avg` | `Float` | yes | — | |
| `rating_count` | `Integer` | no | `0` | |
| `stock_quantity` | `Integer` | yes | — | |
| `category` | `String(64)` | no | — | Indexed (matching key). |
| `observed_at` | `DateTime(tz=True)` | no | seeder fills with `now()` | Snapshot timestamp; reserved for future re-seeds. |

**Indexes:** `ix_competitor_products_source_site`, `ix_competitor_products_category`, `ix_competitor_products_scent`. No unique constraint — the CSV does not provide a stable external id.

**CSV → DB mapping:** straight per-column; `price_tl → price_cents`; pipe-split on `materials`; `observed_at` set to seeder run time (UTC).

---

### 4.6 Relationship summary

```
products  1 ─── *  order_items
products  1 ─── *  returns
products  1 ─── *  reviews
orders    1 ─── *  order_items     (cascade delete)
orders    1 ─── *  returns         (no cascade — returns survive order edits)
competitor_products              (no FK to anything internal)
```

## Contracts

All endpoints are mounted under `/api/v1/`. All responses are JSON. All endpoints follow the same envelope for list responses:

```jsonc
{
  "items": [/* T[] */],
  "total": 1068,    // int — count(*) with the same filters but no limit/offset
  "limit": 50,
  "offset": 0
}
```

Query params common to all list endpoints:

- `limit: int` — default 50, min 1, max 200. Pydantic `Field(50, ge=1, le=200)`.
- `offset: int` — default 0, min 0. Pydantic `Field(0, ge=0)`.

Sorting in v1 is **fixed per endpoint** (see each below). No `?sort=` parameter. Filters are listed per endpoint.

### 5.1 `GET /api/v1/products`

- **Filters:** `category: str?`, `is_active: bool?`, `is_bestseller: bool?`.
- **Sort:** `code ASC`.
- **Response item — `ProductRead`:**
  ```jsonc
  {
    "id": 1, "code": "MUM-001", "name": "Aromaterapi Mumu 1",
    "category": "aromaterapi", "subcategory": "tealight", "scent": "vanilya",
    "burn_time_hours": 30, "weight_grams": 200,
    "price_cents": 25986, "cost_cents": 7991, "currency": "TRY",
    "stock_quantity": 96,
    "materials": ["esansiyel yağ", "pamuk fitil"],
    "is_vegan": true, "is_handmade": true,
    "short_description": "…", "long_description": "…",
    "seo_keywords": ["…"], "images": ["mum001_front.jpg"],
    "rating_avg": 4.4, "rating_count": 8,
    "created_at": "2025-11-12",
    "is_active": true, "is_bestseller": true,
    "tags": ["yeni", "doğal"],
    "dimensions_diameter_cm": 10, "dimensions_height_cm": 6
  }
  ```

### 5.2 `GET /api/v1/orders`

- **Filters:** `status: str?`, `customer_id: str?`, `from_date: date?`, `to_date: date?` (both inclusive, applied to `order_date`).
- **Sort:** `order_date DESC` (most recent first — preserves chart-friendliness after rebase).
- **Eager load:** `items` (always). The frontend will need the line items for the Sipariş Yönetimi stub preview.
- **Response item — `OrderRead`:**
  ```jsonc
  {
    "id": 42, "external_id": "ORD-20240215-0001",
    "customer_id": "USR-0129", "customer_email": "müşteri.129@example.com",
    "order_date": "2026-04-21T18:12:43Z",
    "status": "teslim edildi",
    "subtotal_cents": 107414, "shipping_fee_cents": 0,
    "discount_code": null, "discount_amount_cents": 0,
    "total_cents": 107414, "currency": "TRY",
    "payment_method": "kapıda ödeme",
    "cargo_company": "Aras", "tracking_number": "YK695433590TR",
    "delivered_at": "2026-04-26T12:12:43Z",
    "shipping_city": "İstanbul", "shipping_district": "Beşiktaş",
    "items": [
      {
        "id": 101, "product_id": 15, "product_code": "MUM-015",
        "product_name_snapshot": "Dekoratif Mumu 15",
        "quantity": 2,
        "unit_price_cents": 11771, "discount_cents": 0, "subtotal_cents": 23542,
        "currency": "TRY"
      }
    ]
  }
  ```
  Note `items[].product_code` is denormalized into the response for UI convenience — backend resolves via the eager-loaded `product` relationship.

### 5.3 `GET /api/v1/returns`

- **Filters:** `reason_code: str?`, `refund_status: str?`, `customer_sentiment: str?`.
- **Sort:** `return_date DESC`.
- **Response item — `ReturnRead`:**
  ```jsonc
  {
    "id": 1, "external_id": "RET-0001",
    "order_id": 42, "order_external_id": "ORD-20240414-0007",
    "product_id": 26, "product_code": "MUM-026",
    "customer_id": "USR-0177",
    "return_date": "2025-12-15",
    "reason_code": "hasarlı_kargo", "reason_detail": "Kargo sırasında mum kırılmış geldi.",
    "quantity_returned": 1,
    "refund_amount_cents": 25857, "currency": "TRY",
    "refund_method": "mağaza_kredisi",
    "refund_status": "tamamlandı",
    "customer_sentiment": "nötr",
    "resolved_at": "2025-12-18"
  }
  ```

### 5.4 `GET /api/v1/reviews`

- **Filters:** `product_id: int?`, `sentiment: str?`, `rating: int?` (exact match), `min_rating: int?`.
- **Sort:** `date DESC`.
- **Response item — `ReviewRead`:** mirrors the table 1:1; includes `product_code` denormalized.

### 5.5 `GET /api/v1/competitors`

- **Filters:** `source_site: str?`, `category: str?`, `scent: str?`.
- **Sort:** `source_site ASC, product_name ASC`.
- **Response item — `CompetitorProductRead`:** mirrors the table 1:1.
- **Phase-5 extension** (out of scope for this spec, noted for the implementor): a future query param `product_id: int?` will trigger keyword/material/scent matching. Do not implement now.

### 5.6 `GET /api/v1/dashboard/counts`

- **No params.**
- **Response — `DashboardCounts`:**
  ```jsonc
  {
    "products": 30,
    "orders": 612,
    "order_items": 1068,
    "returns": 25,
    "reviews": 168,
    "competitors": 45
  }
  ```
  Computed via six `SELECT COUNT(*)` queries in one transaction (acceptable for demo scale — under 2k total rows).

### 5.7 `POST /api/v1/demo/reset`

- **Body:** none.
- **Behavior:** runs the seeder in `--force` mode (truncate all six tables, then re-seed). Synchronous (it's small enough; under 2 seconds expected). Returns the post-seed counts in the same shape as `dashboard/counts`.
- **Rate limit:** `slowapi` keyed by client IP — `@limiter.limit("1/minute")`. On 429, response body is `{"detail": "Demo sıfırlama dakikada bir kez yapılabilir."}` (Turkish, since the frontend surfaces it as a toast).
- **Response (200):** same shape as `DashboardCounts`.
- **Response (429):** standard slowapi error response with the Turkish detail above.

## Seeder behavior

File: `backend/seeds/seeder.py`. Exposes a CLI entrypoint (`python -m seeds.seeder [--force]`) **and** an importable async function `await reseed(session, force=False) -> DashboardCounts` used by `POST /api/v1/demo/reset`.

### 6.1 File encoding

The CSVs are **UTF-8 (some with BOM)**. The seeder opens each file with `encoding="utf-8-sig"` so the BOM is stripped transparently when present. (Originally this section called for `cp1254`; live decode of the actual export files showed they are UTF-8 — implementation 2026-05-13 corrected the spec.)

### 6.2 Idempotency

Default behavior:
1. Check `SELECT COUNT(*) FROM products`.
2. If `> 0` and `force=False`: log "skipping seed; products table has N rows" and return current counts. Exit 0.
3. Otherwise proceed.

With `force=True`:
1. `DELETE FROM` each table in FK-safe reverse order: `returns`, `order_items`, `orders`, `reviews`, `competitor_products`, `products`.
2. **Reset autoincrement** on SQLite (`DELETE FROM sqlite_sequence WHERE name = '<table>'`) and on PG (`ALTER SEQUENCE … RESTART`) so successive resets don't produce ever-growing IDs. Implementor: pick the dialect at runtime via `session.bind.dialect.name`.
3. Then run the normal seed.

All inserts are within **one outer transaction**. If any insert raises, the transaction rolls back and no partial state is left.

### 6.3 Date rebase

**Anchor selection:**
1. Read `orders.csv` and find the maximum `order_date` (parsing each as local Istanbul time → UTC). Call this `csv_anchor_utc`.
2. Compute `delta = today_utc_midnight - csv_anchor_utc_midnight` where `today_utc_midnight = datetime.combine(date.today(), time.min, tzinfo=UTC)` and the anchor's date component is used the same way.
3. Result: `delta` is a `timedelta` in whole days, positive (CSV is in the past).

**Application:** every date/datetime field across **all five files** is shifted by `delta`:

- `products.created_at` (Date)
- `orders.order_date`, `orders.delivered_at` (DateTime UTC)
- `returns.return_date`, `returns.resolved_at` (Date)
- `reviews.date` (Date)
- `competitor_products.observed_at` is set to `datetime.now(UTC)` and is not rebased — it represents "when we observed the competitor," which is always "now" from the demo's perspective.

**Why the same delta everywhere:** preserves intra-row and cross-row temporal relationships. `delivered_at` stays N days after `order_date`. `return_date` stays after `order_date`. `reviews.date` stays distributed across the same window as `orders.order_date`. A reviewer browsing the demo sees consistent narrative ("order placed 5 days ago, delivered yesterday, reviewed today").

**Idempotency of rebase:** on `--force` re-seed the CSVs are read fresh, so the anchor is recomputed and the delta updates. No drift.

### 6.4 Seed flow

```text
1. open SQLAlchemy AsyncSession.
2. unless force: check products count → early return.
3. if force: truncate + reset sequences (see 6.2).
4. compute date rebase delta from orders.csv (see 6.3).
5. parse products.csv → list[Product]; bulk_save_objects; flush; build {code: id} map.
6. parse orders.csv → group by order_id:
     - for each group: build Order; append OrderItem rows resolving product_id via the map.
     - assert order-level columns are consistent within each group (log warning on mismatch; first row wins).
   add_all(orders); flush.
7. parse returns.csv → build Return rows resolving order_id (via {external_id: id} map) and product_id; add_all.
8. parse reviews.csv → build Review rows resolving product_id; add_all.
9. parse competitor_products.csv → build CompetitorProduct rows; add_all.
10. commit.
11. compute and log counts: f"Seed complete: products={n1} orders={n2} order_items={n3} returns={n4} reviews={n5} competitors={n6}".
12. return DashboardCounts.
```

### 6.5 Error handling

- **Unknown `item_product_id` in orders.csv** → abort with a hard error. This is a data-integrity bug.
- **Unknown `order_id` or `product_id` in returns.csv** → abort.
- **Unknown `product_id` in reviews.csv** → abort.
- **Malformed numeric/date** → log the row, abort.
- **Mismatched order-level columns within a group** (same `order_id`, different `customer_id` etc.) → log warning, take first row's values, continue.

Logging is via `structlog` (already wired in Phase 1). Use `log.info("seeder.complete", **counts)` and `log.error("seeder.invalid_row", file=…, row=…, reason=…)`.

### 6.6 Startup integration

`backend/app/db/init.py` already runs `Base.metadata.create_all()` on startup. After that call, it must also `await reseed(session, force=False)` so a fresh DB is auto-populated. (The skip-if-non-empty check makes this a no-op on subsequent boots.) Backend-developer: this is a one-line addition to the existing `init_db()` lifespan hook.

## Delivery plan

Ordered. Each step is reviewable in isolation. Steps 1 and 2 can run in parallel by the same agent; steps 4–6 can run in parallel after step 3.

| # | Owner | Deliverable | Depends on |
|---|---|---|---|
| 1 | backend-developer | Pydantic schemas under `app/schemas/` for all six entities + `DashboardCounts`. Pure shape definitions, no DB code. | — |
| 2 | backend-developer | SQLAlchemy 2.x `Mapped[…]` models under `app/db/models/`. Update `app/db/models/__init__.py` and `app/db/init.py` to import them. After this step `docker compose up` must create all six tables. | — |
| 3 | backend-developer | `seeds/seeder.py` + copy CSVs to `seeds/seed_data/`. Wire `await reseed(...)` into the startup lifespan. After this step, fresh `docker compose up` populates the DB with rebased data. | 2 |
| 4 | backend-developer | The five list endpoints (`products`, `orders`, `returns`, `reviews`, `competitors`) + Pydantic-validated query params. Mount routers in `main.py`. | 1, 2 |
| 5 | backend-developer | `GET /api/v1/dashboard/counts`. Single file `app/api/v1/dashboard.py` that Phase 4 will extend. | 2 |
| 6 | backend-developer | `POST /api/v1/demo/reset` with slowapi rate limit + the Turkish 429 message. | 3, 5 |
| 7 | ui-ux-developer | Replace `frontend/src/app/uygulama/page.tsx` placeholder with: (a) six KPI tiles wired to `/api/v1/dashboard/counts` via TanStack Query; (b) a "Demo verisini sıfırla" button (shadcn `<Button>`) calling `/api/v1/demo/reset`; (c) toast success/error via sonner; (d) invalidate the counts query on success so tiles refresh; (e) skeleton on loading, error state with retry. | 5, 6 |

**Exit criteria (Phase 2 close — copied from plan §Phase 2 for the implementor's convenience):**

- `docker compose up` on an empty DB → tables created, seeder runs, no errors in logs.
- `GET /api/v1/products?limit=5` returns 5 rows in `ProductRead` shape.
- `GET /api/v1/dashboard/counts` returns the row counts (`products: 30, orders: ~600, order_items: 1068, returns: 25, reviews: 168, competitors: 45` — exact `orders` depends on the de-duplication of `order_id` in the CSV).
- `/uygulama` renders six tiles with live numbers; clicking "Demo verisini sıfırla" triggers the POST, the tiles refetch, and the order_date of the most recent order is "today" again.
- A second POST within 60 seconds returns 429 with the Turkish toast.

## Risks & open questions

### Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| `cp1254` decoding fails on a stray character. | Low | Medium | Seeder logs the exact byte offset and aborts. We re-export from the original BereketAI if needed. |
| Date rebase produces a `delivered_at` in the future when `today` lands on a weird boundary. | Low | Low | Delta is computed in whole days from the *anchor's date component*, so the relationship `delivered_at > order_date` is preserved; some orders will legitimately have `delivered_at` in the future relative to "now" if the CSV had them in the future relative to the anchor, but the source data does not. Verified by inspection. |
| Frontend tile order doesn't match backend response key order. | Low | Trivial | Tile component takes an explicit `(label, key)` array; the order is the UI's choice. |
| `slowapi` 1/min on `/demo/reset` annoys the user during local dev. | Medium | Low | Backend-developer should make the limit configurable via env (`DEMO_RESET_RATE_LIMIT`, default `"1/minute"`). |
| Seeder running inside the startup lifespan slows boot. | Low | Low | Under 2k rows, expect < 1 s on SQLite. If it ever exceeds, move to a `BackgroundTask` kicked off after `app.startup`. |
| `JSON` column on SQLite stores as TEXT; ad-hoc SQL queries on `materials` won't use indexes. | Medium | Trivial in v1 (no such queries) | Acceptable. Documented. |

### OPEN QUESTIONS (block backend-developer until resolved)

1. **Customer model normalization.** The CSV has `customer_id` + `customer_email` + (in reviews) `customer_name`. We do **not** propose a `customers` table in v1 (the plan cuts `User`/`Tenant`). Confirm: leave customer data denormalized across `orders`/`returns`/`reviews`? *Recommendation: yes — single demo merchant, customers are read-only labels; a `customers` table buys nothing for the demo.*

2. **String vs. Enum for Turkish status fields.** I've specified `String(32)` for `order.status`, `return.reason_code`, `review.sentiment`, etc. with the Turkish literals stored as-is. Alternative: SQLAlchemy `Enum` with a Python enum class. Confirm string approach? *Recommendation: string — avoids locale coupling, makes adding a new status from a future CSV a non-event, and the frontend renders the value directly so there's no mapping layer needed.*

3. **`orders.csv` line-item collation strategy.** The CSV's order-level columns *should* be identical for every row sharing an `order_id`; my spec says the seeder logs a warning and takes the first row on mismatch. Alternative: abort hard on mismatch. *Recommendation: warn-and-continue — the CSV was machine-generated and is probably consistent, but defensive resilience helps the demo survive a sloppy re-export.*

4. **Where does AI enrichment live in Phase 6+?** The CSV ships pre-extracted `review.sentiment` and `return.customer_sentiment`. The e-commerce skill prescribes a sibling enrichment table so we can re-enrich without losing the raw. I've stored them inline on the entity for v1 to keep things simple. Confirm we're OK deferring the sibling table until/unless a future phase re-enriches? *Recommendation: yes — the demo never re-enriches. A future ADR will introduce `review_enrichment` if and when we do.*

5. **`competitor_products.observed_at` semantics on reset.** I've specified that `observed_at` is set to `now(UTC)` at seed time and **is not rebased**. This means after `POST /demo/reset` it's always "now," which is fine for the Phase 5 UI ("scanned X minutes ago"). Confirm? *Recommendation: yes.*

6. **Sort fields are fixed per endpoint (no `?sort=` param).** Confirm we don't want client-controlled sorting in v1. *Recommendation: yes — TanStack Query's table component will sort client-side off the returned page; that's enough for ≤200 rows per page.*

## ADR

None required. Every modeling choice in this spec follows decisions already encoded in `ClaudeAgents/system-architect/skills/ecommerce-domain-modeling.md` (money-as-cents, time-as-UTC, external-ids-as-attributes, append-only for time-series) and `data-pipeline-patterns.md` (idempotent seed, schema validation at the boundary). The deliberate departures (single source = `Product == SKU`, no `Listing` separation; no enrichment sibling) are demo-scope cuts documented as Open Questions, not architectural commitments. If a future phase reverses any of them, the corresponding ADR will be filed then.
