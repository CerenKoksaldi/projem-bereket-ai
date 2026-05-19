"""Pazaryeri Komutanı service.

Computes cross-platform marketplace analytics:
- Overview aggregated per platform (revenue, listing counts, top/weak products)
- Product comparison across platforms (best net-profit platform)
- Optimization context dict fed to the AI prompt
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.marketplace import MarketplaceAccount, MarketplaceListing
from app.db.models.product import Product
from app.schemas.marketplace import (
    MarketplaceListingRead,
    MarketplaceOverview,
    MarketplacePlatformSummary,
    MarketplaceProductComparison,
)


def _listing_to_read(listing: MarketplaceListing) -> MarketplaceListingRead:
    return MarketplaceListingRead(
        id=listing.id,
        marketplace_id=listing.marketplace_id,
        marketplace_name=listing.marketplace.name,
        marketplace_code=listing.marketplace.code,
        product_id=listing.product_id,
        external_listing_id=listing.external_listing_id,
        listing_price_cents=listing.listing_price_cents,
        listing_stock=listing.listing_stock,
        status=listing.status,
        sale_count_30d=listing.sale_count_30d,
        view_count_30d=listing.view_count_30d,
        last_updated_at=listing.last_updated_at,
    )


async def compute_marketplace_overview(db: AsyncSession, profile_id: int = 1) -> MarketplaceOverview:
    """Aggregate per-platform: listing counts, revenue, top/weak products."""

    stmt = (
        select(MarketplaceAccount)
        .options(
            selectinload(MarketplaceAccount.listings).selectinload(
                MarketplaceListing.product
            )
        )
        .order_by(MarketplaceAccount.id)
    )
    result = await db.execute(stmt)
    accounts = result.scalars().all()

    platforms: list[MarketplacePlatformSummary] = []
    grand_revenue = 0
    grand_listings = 0

    for account in accounts:
        listings = [
            lst for lst in account.listings
            if lst.product and lst.product.business_profile_id == profile_id
        ]
        list_count = len(listings)
        active_count = sum(1 for lst in listings if lst.status == "active")

        # Revenue = price * sales for each listing
        total_revenue = sum(
            lst.listing_price_cents * lst.sale_count_30d for lst in listings
        )

        avg_price = (
            round(sum(lst.listing_price_cents for lst in listings) / list_count)
            if list_count > 0
            else 0
        )

        # Sort by revenue descending for top/weak
        sorted_by_revenue = sorted(
            listings,
            key=lambda lst: lst.listing_price_cents * lst.sale_count_30d,
            reverse=True,
        )
        top_3 = sorted_by_revenue[:3]
        weak_3 = sorted_by_revenue[-3:] if list_count >= 3 else sorted_by_revenue

        top_products = [
            {
                "product_id": lst.product_id,
                "product_name": lst.product.name if lst.product else "",
                "revenue_cents": lst.listing_price_cents * lst.sale_count_30d,
                "sale_count_30d": lst.sale_count_30d,
            }
            for lst in top_3
        ]
        weak_products = [
            {
                "product_id": lst.product_id,
                "product_name": lst.product.name if lst.product else "",
                "revenue_cents": lst.listing_price_cents * lst.sale_count_30d,
                "sale_count_30d": lst.sale_count_30d,
            }
            for lst in weak_3
        ]

        grand_revenue += total_revenue
        grand_listings += list_count

        platforms.append(
            MarketplacePlatformSummary(
                marketplace_id=account.id,
                name=account.name,
                code=account.code,
                color_hex=account.color_hex,
                commission_rate=account.commission_rate,
                list_count=list_count,
                active_count=active_count,
                total_revenue_cents=total_revenue,
                avg_price_cents=avg_price,
                top_products=top_products,
                weak_products=weak_products,
            )
        )

    return MarketplaceOverview(
        platforms=platforms,
        total_revenue_cents=grand_revenue,
        total_listings=grand_listings,
    )


async def get_product_comparison(
    db: AsyncSession, product_id: int
) -> MarketplaceProductComparison:
    """Return the listings for a product across all platforms + best/worst identification."""

    # Load product
    product_result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = product_result.scalar_one_or_none()
    if product is None:
        raise ValueError(f"Ürün bulunamadı: id={product_id}")

    # Load listings for this product with marketplace eagerly loaded
    stmt = (
        select(MarketplaceListing)
        .where(MarketplaceListing.product_id == product_id)
        .options(selectinload(MarketplaceListing.marketplace))
        .order_by(MarketplaceListing.marketplace_id)
    )
    result = await db.execute(stmt)
    listings = result.scalars().all()

    listings_read = [_listing_to_read(lst) for lst in listings]

    # Best = highest net profit (price * (1 - commission) * sales)
    # Worst = lowest net profit
    def net_profit(lst: MarketplaceListing) -> float:
        commission = lst.marketplace.commission_rate if lst.marketplace else 0.0
        return lst.listing_price_cents * (1.0 - commission) * lst.sale_count_30d

    best_platform_code = ""
    worst_platform_code = ""
    if listings:
        best = max(listings, key=net_profit)
        worst = min(listings, key=net_profit)
        best_platform_code = best.marketplace.code if best.marketplace else ""
        worst_platform_code = worst.marketplace.code if worst.marketplace else ""

    return MarketplaceProductComparison(
        product={
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "base_price_cents": product.price_cents,
        },
        listings_by_platform=listings_read,
        best_platform_code=best_platform_code,
        worst_platform_code=worst_platform_code,
    )


async def compute_optimization_context(db: AsyncSession, product_id: int) -> dict:
    """Build the data block fed to the AI optimization prompt.

    Returns product info + per-platform price/commission/sales/stock.
    """
    comparison = await get_product_comparison(db, product_id)

    # Fetch commission rates from the DB to enrich the platform dicts
    stmt = select(MarketplaceAccount).options(selectinload(MarketplaceAccount.listings))
    result = await db.execute(stmt)
    accounts = {acc.code: acc for acc in result.scalars().all()}

    platforms = []
    for listing in comparison.listings_by_platform:
        acc = accounts.get(listing.marketplace_code)
        commission = acc.commission_rate if acc else 0.0
        platforms.append(
            {
                "name": listing.marketplace_name,
                "commission_rate": commission,
                "listing_price_cents": listing.listing_price_cents,
                "listing_stock": listing.listing_stock,
                "sale_count_30d": listing.sale_count_30d,
                "view_count_30d": listing.view_count_30d,
            }
        )

    return {
        "product_name": comparison.product["name"],
        "product_category": comparison.product["category"],
        "base_price_cents": comparison.product["base_price_cents"],
        "platforms": platforms,
    }
