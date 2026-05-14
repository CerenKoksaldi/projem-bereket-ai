from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.product import Product
from app.db.models.review import Review
from app.db.session import get_db
from app.schemas.page import Page
from app.schemas.review import ReviewFilterParams, ReviewRead

router = APIRouter(prefix="/reviews", tags=["reviews"])


def _build_review_read(review: Review) -> ReviewRead:
    return ReviewRead(
        id=review.id,
        external_id=review.external_id,
        product_id=review.product_id,
        product_code=review.product.code if review.product is not None else None,
        customer_id=review.customer_id,
        customer_name=review.customer_name,
        rating=review.rating,
        title=review.title,
        body=review.body,
        sentiment=review.sentiment,
        verified_purchase=review.verified_purchase,
        helpful_votes=review.helpful_votes,
        date=review.date,
        reply_from_seller=review.reply_from_seller,
    )


@router.get("", response_model=Page[ReviewRead])
async def list_reviews(
    params: ReviewFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[ReviewRead]:
    """Return a paginated list of product reviews, sorted by date DESC."""
    base_query = select(Review)

    if params.product_id is not None:
        base_query = base_query.where(Review.product_id == params.product_id)
    if params.sentiment is not None:
        base_query = base_query.where(Review.sentiment == params.sentiment)
    if params.rating is not None:
        base_query = base_query.where(Review.rating == params.rating)
    if params.min_rating is not None:
        base_query = base_query.where(Review.rating >= params.min_rating)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.options(selectinload(Review.product))
        .order_by(Review.date.desc())
        .limit(params.limit)
        .offset(params.offset)
    )
    reviews = list(items_result.scalars().all())

    return Page[ReviewRead](
        items=[_build_review_read(r) for r in reviews],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
