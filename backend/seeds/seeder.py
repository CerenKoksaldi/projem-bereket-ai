"""Idempotent CSV seeder for the BereketAI v2 demo database.

CLI usage:
    python -m seeds.seeder           # skip if DB already has data
    python -m seeds.seeder --force   # truncate all tables and re-seed

Importable async function (call from async context):
    from seeds.seeder import reseed
    counts = await reseed(async_session_factory, force=False)

The heavy lifting is synchronous (csv I/O + SQLAlchemy sync Core inserts).
``reseed`` creates its own sync engine from the async engine, runs the seed
in a thread via ``asyncio.to_thread``, and returns a DashboardCounts.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import datetime
import sys
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session, sessionmaker

if TYPE_CHECKING:
    from app.schemas.dashboard import DashboardCounts

log = structlog.get_logger()

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

_HERE = Path(__file__).parent
SEED_DATA_DIR = _HERE / "seed_data"

ISTANBUL = ZoneInfo("Europe/Istanbul")
UTC = ZoneInfo("UTC")

# ---------------------------------------------------------------------------
# Money helpers
# ---------------------------------------------------------------------------


def to_cents(value: Any) -> int:
    """Convert a TL string/float/int to integer cents using ROUND_HALF_EVEN."""
    return int(
        Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN) * 100
    )


# ---------------------------------------------------------------------------
# Date / time helpers
# ---------------------------------------------------------------------------


def parse_date(value: str) -> datetime.date:
    return datetime.date.fromisoformat(value.strip())


def parse_datetime_istanbul_to_utc(value: str) -> datetime.datetime:
    """Parse a bare ISO datetime (no tz offset) as Europe/Istanbul, convert to UTC."""
    naive = datetime.datetime.fromisoformat(value.strip())
    return naive.replace(tzinfo=ISTANBUL).astimezone(UTC)


def rebase_date(d: datetime.date, delta: datetime.timedelta) -> datetime.date:
    return d + delta


def rebase_datetime(dt: datetime.datetime, delta: datetime.timedelta) -> datetime.datetime:
    return dt + delta


# ---------------------------------------------------------------------------
# Pipe-separated list parser
# ---------------------------------------------------------------------------


def parse_pipe_list(value: str) -> list[str]:
    if not value or not value.strip():
        return []
    return [s.strip() for s in value.split("|") if s.strip()]


# ---------------------------------------------------------------------------
# Boolean parser
# ---------------------------------------------------------------------------


def parse_bool(value: str, default: bool = False) -> bool:
    stripped = value.strip().lower() if value else ""
    if stripped == "true":
        return True
    if stripped == "false":
        return False
    return default


# ---------------------------------------------------------------------------
# CSV reader
# ---------------------------------------------------------------------------


def read_csv(filename: str) -> list[dict[str, str]]:
    """Read a CSV from seed_data/ and return a list of row dicts.

    Encoding: ``utf-8-sig`` strips a UTF-8 BOM if present and handles plain
    UTF-8 files without one. The original BereketAI exports were produced on a
    Turkish Windows machine; after inspection the copies in seed_data/ are
    UTF-8 (with some files carrying a BOM), not cp1254.
    """
    path = SEED_DATA_DIR / filename
    with open(path, encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return list(reader)


# ---------------------------------------------------------------------------
# Delta computation
# ---------------------------------------------------------------------------


def compute_rebase_delta(rows: list[dict[str, str]]) -> datetime.timedelta:
    """Find max(order_date) in orders CSV rows; return today_utc_date - anchor_date."""
    max_date: datetime.date | None = None
    for row in rows:
        raw = row.get("order_date", "").strip()
        if not raw:
            continue
        d = parse_datetime_istanbul_to_utc(raw).date()
        if max_date is None or d > max_date:
            max_date = d
    if max_date is None:
        raise ValueError("orders.csv has no parseable order_date values")
    today_utc = datetime.datetime.now(UTC).date()
    return datetime.timedelta(days=(today_utc - max_date).days)


# ---------------------------------------------------------------------------
# Sync core — all DB work happens here, in a plain SQLAlchemy Session
# ---------------------------------------------------------------------------


def _truncate_sync(session: Session) -> None:
    """Truncate all tables in FK-safe order and reset auto-increment sequences."""
    dialect = session.bind.dialect.name  # type: ignore[union-attr]
    tables = ["returns", "order_items", "orders", "reviews", "competitor_products", "products"]

    for table in tables:
        session.execute(text(f"DELETE FROM {table}"))  # noqa: S608

    if dialect == "sqlite":
        # sqlite_sequence only exists if a table was created with AUTOINCREMENT.
        # Our schema uses BigIntPK without AUTOINCREMENT, so this is usually missing.
        seq_exists = session.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'")
        ).scalar()
        if seq_exists:
            for table in tables:
                session.execute(
                    text("DELETE FROM sqlite_sequence WHERE name = :t"), {"t": table}
                )
    elif dialect == "postgresql":
        for table in tables:
            session.execute(
                text(f"ALTER SEQUENCE {table}_id_seq RESTART WITH 1")  # noqa: S608
            )
    session.flush()
    log.info("seeder.truncate.complete", tables=tables)


def _seed_products_sync(
    session: Session, rows: list[dict[str, str]], delta: datetime.timedelta
) -> dict[str, int]:
    from app.db.models.product import Product  # noqa: PLC0415

    objects = []
    for row in rows:
        code = row["product_id"].strip()
        p = Product(
            code=code,
            name=row["name"].strip(),
            category=row["category"].strip(),
            subcategory=row["subcategory"].strip() or None,
            scent=row["scent"].strip() or None,
            burn_time_hours=int(row["burn_time_hours"]) if row["burn_time_hours"].strip() else None,
            weight_grams=int(row["weight_grams"]) if row["weight_grams"].strip() else None,
            price_cents=to_cents(row["price_tl"]),
            cost_cents=to_cents(row["cost_tl"]),
            currency="TRY",
            stock_quantity=int(row["stock_quantity"]),
            materials=parse_pipe_list(row["materials"]),
            is_vegan=parse_bool(row["is_vegan"]),
            is_handmade=parse_bool(row["is_handmade"]),
            short_description=row["short_description"].strip() or None,
            long_description=row["long_description"].strip() or None,
            seo_keywords=parse_pipe_list(row["seo_keywords"]),
            images=parse_pipe_list(row["images"]),
            rating_avg=float(row["rating_avg"]) if row["rating_avg"].strip() else None,
            rating_count=int(row["rating_count"]) if row["rating_count"].strip() else 0,
            created_at=rebase_date(parse_date(row["created_at"]), delta),
            is_active=parse_bool(row["is_active"], default=True),
            is_bestseller=parse_bool(row["is_bestseller"], default=False),
            tags=parse_pipe_list(row["tags"]),
            dimensions_diameter_cm=(
                int(row["dimensions_cm.diameter"])
                if row["dimensions_cm.diameter"].strip()
                else None
            ),
            dimensions_height_cm=(
                int(row["dimensions_cm.height"])
                if row["dimensions_cm.height"].strip()
                else None
            ),
        )
        objects.append(p)

    session.add_all(objects)
    session.flush()
    return {p.code: p.id for p in objects}


_ORDER_LEVEL_COLS = [
    "customer_id", "customer_email", "order_date", "status",
    "subtotal_tl", "shipping_fee_tl", "discount_code", "discount_amount_tl",
    "total_tl", "payment_method", "cargo_company", "tracking_number",
    "delivered_at", "shipping_address_city", "shipping_address_district",
]


def _seed_orders_sync(
    session: Session,
    rows: list[dict[str, str]],
    product_map: dict[str, int],
    delta: datetime.timedelta,
) -> dict[str, int]:
    from app.db.models.order import Order, OrderItem  # noqa: PLC0415

    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        oid = row["order_id"].strip()
        groups.setdefault(oid, []).append(row)

    order_objects = []

    for ext_id, group in groups.items():
        first = group[0]
        for other in group[1:]:
            for col in _ORDER_LEVEL_COLS:
                if first.get(col, "").strip() != other.get(col, "").strip():
                    log.warning(
                        "seeder.order_mismatch",
                        order_id=ext_id,
                        column=col,
                        first=first.get(col),
                        other=other.get(col),
                    )

        order_date_utc = rebase_datetime(
            parse_datetime_istanbul_to_utc(first["order_date"]), delta
        )
        delivered_raw = first.get("delivered_at", "").strip()
        delivered_at_utc = (
            rebase_datetime(parse_datetime_istanbul_to_utc(delivered_raw), delta)
            if delivered_raw
            else None
        )

        order = Order(
            external_id=ext_id,
            customer_id=first["customer_id"].strip(),
            customer_email=first["customer_email"].strip(),
            order_date=order_date_utc,
            status=first["status"].strip(),
            subtotal_cents=to_cents(first["subtotal_tl"]),
            shipping_fee_cents=to_cents(first["shipping_fee_tl"]),
            discount_code=first.get("discount_code", "").strip() or None,
            discount_amount_cents=to_cents(first["discount_amount_tl"]),
            total_cents=to_cents(first["total_tl"]),
            currency="TRY",
            payment_method=first.get("payment_method", "").strip() or None,
            cargo_company=first.get("cargo_company", "").strip() or None,
            tracking_number=first.get("tracking_number", "").strip() or None,
            delivered_at=delivered_at_utc,
            shipping_city=first.get("shipping_address_city", "").strip() or None,
            shipping_district=first.get("shipping_address_district", "").strip() or None,
        )

        for item_row in group:
            item_code = item_row["item_product_id"].strip()
            product_id = product_map.get(item_code)
            if product_id is None:
                raise ValueError(
                    f"orders.csv references unknown product code '{item_code}' "
                    f"in order '{ext_id}'. Seed the products table first."
                )
            order.items.append(
                OrderItem(
                    product_id=product_id,
                    product_name_snapshot=item_row["item_product_name"].strip(),
                    quantity=int(item_row["item_quantity"]),
                    unit_price_cents=to_cents(item_row["item_unit_price_tl"]),
                    discount_cents=to_cents(item_row["item_discount_tl"]),
                    subtotal_cents=to_cents(item_row["item_subtotal_tl"]),
                    currency="TRY",
                )
            )

        order_objects.append(order)

    session.add_all(order_objects)
    session.flush()
    return {o.external_id: o.id for o in order_objects}


def _seed_returns_sync(
    session: Session,
    rows: list[dict[str, str]],
    order_map: dict[str, int],
    product_map: dict[str, int],
    delta: datetime.timedelta,
) -> None:
    from app.db.models.return_item import ReturnItem  # noqa: PLC0415

    objects = []
    for row in rows:
        ext_id = row["return_id"].strip()
        order_id = order_map.get(row["order_id"].strip())
        if order_id is None:
            raise ValueError(f"returns.csv row '{ext_id}' references unknown order '{row['order_id']}'.")
        product_id = product_map.get(row["product_id"].strip())
        if product_id is None:
            raise ValueError(f"returns.csv row '{ext_id}' references unknown product '{row['product_id']}'.")

        resolved_raw = row.get("resolved_at", "").strip()
        objects.append(
            ReturnItem(
                external_id=ext_id,
                order_id=order_id,
                product_id=product_id,
                customer_id=row["customer_id"].strip(),
                return_date=rebase_date(parse_date(row["return_date"]), delta),
                reason_code=row["reason_code"].strip(),
                reason_detail=row.get("reason_detail", "").strip() or None,
                quantity_returned=int(row["quantity_returned"]),
                refund_amount_cents=to_cents(row["refund_amount_tl"]),
                currency="TRY",
                refund_method=row.get("refund_method", "").strip() or None,
                refund_status=row["refund_status"].strip(),
                customer_sentiment=row["customer_sentiment"].strip(),
                resolved_at=rebase_date(parse_date(resolved_raw), delta) if resolved_raw else None,
            )
        )
    session.add_all(objects)
    session.flush()


def _seed_reviews_sync(
    session: Session,
    rows: list[dict[str, str]],
    product_map: dict[str, int],
    delta: datetime.timedelta,
) -> None:
    from app.db.models.review import Review  # noqa: PLC0415

    objects = []
    for row in rows:
        ext_id = row["review_id"].strip()
        product_id = product_map.get(row["product_id"].strip())
        if product_id is None:
            raise ValueError(f"reviews.csv row '{ext_id}' references unknown product '{row['product_id']}'.")
        objects.append(
            Review(
                external_id=ext_id,
                product_id=product_id,
                customer_id=row["customer_id"].strip(),
                customer_name=row["customer_name"].strip(),
                rating=int(row["rating"]),
                title=row.get("title", "").strip() or None,
                body=row["body"].strip(),
                sentiment=row["sentiment"].strip(),
                verified_purchase=parse_bool(row.get("verified_purchase", "False")),
                helpful_votes=int(row.get("helpful_votes", "0") or "0"),
                date=rebase_date(parse_date(row["date"]), delta),
                reply_from_seller=row.get("reply_from_seller", "").strip() or None,
            )
        )
    session.add_all(objects)
    session.flush()


def _seed_competitors_sync(session: Session, rows: list[dict[str, str]]) -> None:
    from app.db.models.competitor_product import CompetitorProduct  # noqa: PLC0415

    now_utc = datetime.datetime.now(UTC)
    objects = []
    for row in rows:
        objects.append(
            CompetitorProduct(
                source_site=row["source_site"].strip(),
                product_name=row["product_name"].strip(),
                price_cents=to_cents(row["price_tl"]),
                currency="TRY",
                description=row.get("description", "").strip() or None,
                scent=row.get("scent", "").strip() or None,
                materials=parse_pipe_list(row.get("materials", "")),
                rating_avg=float(row["rating_avg"]) if row.get("rating_avg", "").strip() else None,
                rating_count=int(row.get("rating_count", "0") or "0"),
                stock_quantity=(
                    int(row["stock_quantity"]) if row.get("stock_quantity", "").strip() else None
                ),
                category=row["category"].strip(),
                observed_at=now_utc,
            )
        )
    session.add_all(objects)
    session.flush()


def _get_counts_sync(session: Session) -> dict[str, int]:
    tables = {
        "products": "products",
        "orders": "orders",
        "order_items": "order_items",
        "returns": "returns",
        "reviews": "reviews",
        "competitors": "competitor_products",
    }
    return {
        key: session.execute(text(f"SELECT COUNT(*) FROM {tbl}")).scalar()  # noqa: S608
        for key, tbl in tables.items()
    }


def _run_seed_sync(sync_url: str, force: bool) -> dict[str, int]:
    """Pure-sync seed function — safe to call from any thread."""
    engine = create_engine(sync_url)
    SyncSession = sessionmaker(engine, autoflush=True)  # noqa: N806

    with SyncSession() as session:
        product_count: int = session.execute(
            text("SELECT COUNT(*) FROM products")
        ).scalar() or 0

        if product_count > 0 and not force:
            log.info("seeder.skip", reason="products table already has rows", count=product_count)
            counts = _get_counts_sync(session)
            return counts

        if force:
            _truncate_sync(session)

        product_rows = read_csv("products.csv")
        order_rows = read_csv("orders.csv")
        return_rows = read_csv("returns.csv")
        review_rows = read_csv("reviews.csv")
        competitor_rows = read_csv("competitor_products.csv")

        delta = compute_rebase_delta(order_rows)
        log.info("seeder.rebase_delta", delta_days=delta.days)

        product_map = _seed_products_sync(session, product_rows, delta)
        order_map = _seed_orders_sync(session, order_rows, product_map, delta)
        _seed_returns_sync(session, return_rows, order_map, product_map, delta)
        _seed_reviews_sync(session, review_rows, product_map, delta)
        _seed_competitors_sync(session, competitor_rows)

        session.commit()

        counts = _get_counts_sync(session)
        log.info(
            "seeder.complete",
            products=counts["products"],
            orders=counts["orders"],
            order_items=counts["order_items"],
            returns=counts["returns"],
            reviews=counts["reviews"],
            competitors=counts["competitors"],
        )
        return counts


# ---------------------------------------------------------------------------
# Public async API
# ---------------------------------------------------------------------------


async def reseed(async_session: AsyncSession, force: bool = False) -> DashboardCounts:
    """Async entry point: extracts the sync DB URL from the async engine and seeds.

    Runs ``_run_seed_sync`` in a thread via ``asyncio.to_thread`` so the
    event loop is never blocked. Returns a ``DashboardCounts`` with post-seed counts.
    """
    from app.schemas.dashboard import DashboardCounts  # noqa: PLC0415

    # Derive the sync URL from the async engine bound to this session
    async_engine = async_session.get_bind()
    async_url = str(async_engine.url)
    # Convert async driver to sync: sqlite+aiosqlite → sqlite, postgresql+asyncpg → postgresql
    sync_url = async_url.replace("+aiosqlite", "").replace("+asyncpg", "")

    counts = await asyncio.to_thread(_run_seed_sync, sync_url, force)
    return DashboardCounts(**counts)


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------


async def _cli_main() -> None:
    parser = argparse.ArgumentParser(description="BereketAI v2 demo data seeder")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    backend_dir = Path(__file__).parent.parent
    if str(backend_dir) not in sys.path:
        sys.path.insert(0, str(backend_dir))

    import app.db.models  # noqa: F401, PLC0415

    from app.db.session import _session_factory  # noqa: PLC0415
    from app.observability.logging import configure_logging  # noqa: PLC0415

    configure_logging()

    async with _session_factory() as session:
        counts = await reseed(session, args.force)

    print(f"Seed complete: {counts.model_dump()}")


if __name__ == "__main__":
    asyncio.run(_cli_main())
