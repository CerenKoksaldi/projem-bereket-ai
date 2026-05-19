import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.models.review import Review
from app.db.session import get_db
from app.schemas.analytics import AnalyticsData, CategorySale, DailySale, RatingPoint, TopProduct
from app.services.active_profile import CurrentProfileId

router = APIRouter(prefix="/analytics", tags=["analytics"])

_DAILY_SALES_DAYS = 30
_TOP_PRODUCTS_LIMIT = 5


@router.get("", response_model=AnalyticsData)
async def get_analytics(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> AnalyticsData:
    """Aggregate data used by the Strateji Odası visual-analysis panel.

    Four cheap aggregate queries — all safe at demo scale (< 2 k rows).
    """
    cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(
        days=_DAILY_SALES_DAYS
    )

    # ── Daily sales (last 30 days) ───────────────────────────────────────────
    daily_rows = (
        await db.execute(
            select(
                func.strftime("%Y-%m-%d", Order.order_date).label("date"),
                func.sum(Order.total_cents).label("total_cents"),
                func.count(Order.id).label("order_count"),
            )
            .where(Order.order_date >= cutoff, Order.business_profile_id == profile_id)
            .group_by(text("date"))
            .order_by(text("date"))
        )
    ).all()

    daily_sales = [
        DailySale(
            date=row.date,
            total_cents=int(row.total_cents or 0),
            order_count=int(row.order_count or 0),
        )
        for row in daily_rows
    ]

    # ── Sales by product category ────────────────────────────────────────────
    cat_rows = (
        await db.execute(
            select(
                Product.category,
                func.sum(OrderItem.subtotal_cents).label("total_cents"),
                func.count(func.distinct(Order.id)).label("order_count"),
            )
            .join(Product, OrderItem.product_id == Product.id)
            .join(Order, OrderItem.order_id == Order.id)
            .where(Order.business_profile_id == profile_id)
            .group_by(Product.category)
            .order_by(func.sum(OrderItem.subtotal_cents).desc())
        )
    ).all()

    sales_by_category = [
        CategorySale(
            category=row.category,
            total_cents=int(row.total_cents or 0),
            order_count=int(row.order_count or 0),
        )
        for row in cat_rows
    ]

    # ── Top products by quantity sold ────────────────────────────────────────
    top_rows = (
        await db.execute(
            select(
                OrderItem.product_name_snapshot.label("name"),
                func.sum(OrderItem.quantity).label("total_quantity"),
                func.sum(OrderItem.subtotal_cents).label("total_cents"),
            )
            .join(Order, OrderItem.order_id == Order.id)
            .where(Order.business_profile_id == profile_id)
            .group_by(OrderItem.product_name_snapshot)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(_TOP_PRODUCTS_LIMIT)
        )
    ).all()

    top_products = [
        TopProduct(
            name=row.name,
            total_quantity=int(row.total_quantity or 0),
            total_cents=int(row.total_cents or 0),
        )
        for row in top_rows
    ]

    # ── Rating distribution (reviews) ────────────────────────────────────────
    rating_rows = (
        await db.execute(
            select(
                Review.rating,
                func.count(Review.id).label("count"),
            )
            .where(Review.business_profile_id == profile_id)
            .group_by(Review.rating)
            .order_by(Review.rating)
        )
    ).all()

    by_rating: dict[int, int] = {row.rating: int(row.count) for row in rating_rows}
    rating_distribution = [
        RatingPoint(rating=r, count=by_rating.get(r, 0)) for r in range(1, 6)
    ]

    return AnalyticsData(
        daily_sales=daily_sales,
        sales_by_category=sales_by_category,
        top_products=top_products,
        rating_distribution=rating_distribution,
    )
