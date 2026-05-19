from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.order import Order
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.db.session import get_db
from app.schemas.page import Page
from app.schemas.return_item import ReturnFilterParams, ReturnRead
from app.services.active_profile import CurrentProfileId

router = APIRouter(prefix="/returns", tags=["returns"])


def _build_return_read(ret: ReturnItem) -> ReturnRead:
    return ReturnRead(
        id=ret.id,
        external_id=ret.external_id,
        order_id=ret.order_id,
        order_external_id=ret.order.external_id if ret.order is not None else None,
        product_id=ret.product_id,
        product_code=ret.product.code if ret.product is not None else None,
        customer_id=ret.customer_id,
        return_date=ret.return_date,
        reason_code=ret.reason_code,
        reason_detail=ret.reason_detail,
        quantity_returned=ret.quantity_returned,
        refund_amount_cents=ret.refund_amount_cents,
        currency=ret.currency,
        refund_method=ret.refund_method,
        refund_status=ret.refund_status,
        customer_sentiment=ret.customer_sentiment,
        resolved_at=ret.resolved_at,
    )


@router.get("", response_model=Page[ReturnRead])
async def list_returns(
    profile_id: CurrentProfileId,
    params: ReturnFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[ReturnRead]:
    """Return a paginated list of customer returns, sorted by return_date DESC."""
    base_query = select(ReturnItem).where(ReturnItem.business_profile_id == profile_id)

    if params.reason_code is not None:
        base_query = base_query.where(ReturnItem.reason_code == params.reason_code)
    if params.refund_status is not None:
        base_query = base_query.where(ReturnItem.refund_status == params.refund_status)
    if params.customer_sentiment is not None:
        base_query = base_query.where(ReturnItem.customer_sentiment == params.customer_sentiment)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.options(
            selectinload(ReturnItem.order),
            selectinload(ReturnItem.product),
        )
        .order_by(ReturnItem.return_date.desc())
        .limit(params.limit)
        .offset(params.offset)
    )
    returns = list(items_result.scalars().all())

    return Page[ReturnRead](
        items=[_build_return_read(r) for r in returns],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
