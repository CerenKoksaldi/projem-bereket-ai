"""Idempotent marketplace seeder for BereketAI v2.

Creates 3 MarketplaceAccount rows and 3 MarketplaceListing rows per product
(one listing per platform). All values are deterministic so re-running with
--force produces consistent, reproducible demo data.

Usage (called from seeds/seeder.py):
    from seeds.marketplace_seed import seed_marketplaces
    seed_marketplaces(session)  # session: sqlalchemy.orm.Session (sync)
"""

from __future__ import annotations

import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

import structlog

log = structlog.get_logger()

UTC = ZoneInfo("UTC")

# Platform definitions — order matters for deterministic sale counts
_PLATFORMS = [
    {
        "name": "Trendyol",
        "code": "trendyol",
        "commission_rate": 0.18,
        "color_hex": "#F27A1A",
        "logo_url": None,
        "price_factor": 1.00,   # no markup
        "stock_share": 0.50,    # 50% of total stock
        "platform_index": 1,
    },
    {
        "name": "Hepsiburada",
        "code": "hepsiburada",
        "commission_rate": 0.15,
        "color_hex": "#FF6000",
        "logo_url": None,
        "price_factor": 1.03,   # +3% markup
        "stock_share": 0.30,    # 30% of total stock
        "platform_index": 2,
    },
    {
        "name": "N11",
        "code": "n11",
        "commission_rate": 0.12,
        "color_hex": "#F8D000",
        "logo_url": None,
        "price_factor": 0.98,   # -2% discount
        "stock_share": 0.20,    # 20% of total stock
        "platform_index": 3,
    },
]

# External listing ID prefixes per platform
_EXTERNAL_ID_PREFIXES = {
    "trendyol": "TY",
    "hepsiburada": "HB",
    "n11": "N11",
}


def seed_marketplaces(session: Session) -> None:
    """Create marketplace accounts and listings (idempotent).

    Checks if any marketplace accounts already exist before creating.
    Does NOT check individual listings — if accounts exist, all listings
    are assumed to have been seeded already. The caller (seeder.py) must
    handle truncation before calling this when force=True.
    """
    from app.db.models.marketplace import MarketplaceAccount, MarketplaceListing  # noqa: PLC0415
    from app.db.models.product import Product  # noqa: PLC0415

    # Idempotency guard
    existing_count: int = session.execute(
        text("SELECT COUNT(*) FROM marketplace_accounts")
    ).scalar() or 0

    if existing_count > 0:
        log.info(
            "seeder.marketplace.skip",
            reason="marketplace_accounts already populated",
            count=existing_count,
        )
        return

    now_utc = datetime.datetime.now(UTC)

    # Create the 3 marketplace accounts
    account_map: dict[str, MarketplaceAccount] = {}
    for p in _PLATFORMS:
        account = MarketplaceAccount(
            name=p["name"],
            code=p["code"],
            commission_rate=p["commission_rate"],
            color_hex=p["color_hex"],
            logo_url=p["logo_url"],
            is_connected=True,
            last_sync_at=now_utc,
        )
        session.add(account)
        account_map[p["code"]] = account

    session.flush()  # populate PKs

    # Load all products
    products = session.execute(
        text("SELECT id, price_cents, stock_quantity FROM products ORDER BY id")
    ).fetchall()

    if not products:
        log.warning("seeder.marketplace.no_products", reason="products table is empty")
        return

    listings: list[MarketplaceListing] = []

    for product_row in products:
        product_id: int = product_row[0]
        price_cents: int = product_row[1]
        total_stock: int = product_row[2]

        # Distribute stock across platforms: 50 / 30 / 20
        stocks = [
            int(total_stock * 0.50),
            int(total_stock * 0.30),
            int(total_stock * 0.20),
        ]
        # Remainder goes to first platform to avoid rounding loss
        remainder = total_stock - sum(stocks)
        stocks[0] += remainder

        for idx, p in enumerate(_PLATFORMS):
            account = account_map[p["code"]]
            platform_index: int = p["platform_index"]
            prefix = _EXTERNAL_ID_PREFIXES[p["code"]]
            external_id = f"{prefix}-{product_id:05d}"

            # Price with platform-specific factor (round to integer cents)
            listing_price = int(round(price_cents * p["price_factor"]))

            # Deterministic pseudo-random sales
            sale_count = (product_id * platform_index) % 50 + 5

            # Stock allocated to this platform
            listing_stock = stocks[idx]

            # Status based on stock
            status = "active" if listing_stock > 0 else "out_of_stock"

            # Views proportional to sales + some product variance
            view_count = sale_count * (15 + product_id % 10)

            listing = MarketplaceListing(
                marketplace_id=account.id,
                product_id=product_id,
                external_listing_id=external_id,
                listing_price_cents=listing_price,
                listing_stock=listing_stock,
                status=status,
                sale_count_30d=sale_count,
                view_count_30d=view_count,
                last_updated_at=now_utc,
            )
            listings.append(listing)

    session.add_all(listings)
    session.flush()

    log.info(
        "seeder.marketplace.complete",
        accounts=len(account_map),
        listings=len(listings),
    )
