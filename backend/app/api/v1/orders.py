import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.session import get_db
from app.schemas.order import OrderFilterParams, OrderItemRead, OrderRead
from app.schemas.page import Page

router = APIRouter(prefix="/orders", tags=["orders"])


def _build_item_read(item: OrderItem) -> OrderItemRead:
    """Build an OrderItemRead, resolving product_code from the eager-loaded product."""
    return OrderItemRead(
        id=item.id,
        product_id=item.product_id,
        product_code=item.product.code if item.product is not None else None,
        product_name_snapshot=item.product_name_snapshot,
        quantity=item.quantity,
        unit_price_cents=item.unit_price_cents,
        discount_cents=item.discount_cents,
        subtotal_cents=item.subtotal_cents,
        currency=item.currency,
    )


def _build_order_read(order: Order) -> OrderRead:
    return OrderRead(
        id=order.id,
        external_id=order.external_id,
        customer_id=order.customer_id,
        customer_email=order.customer_email,
        order_date=order.order_date,
        status=order.status,
        subtotal_cents=order.subtotal_cents,
        shipping_fee_cents=order.shipping_fee_cents,
        discount_code=order.discount_code,
        discount_amount_cents=order.discount_amount_cents,
        total_cents=order.total_cents,
        currency=order.currency,
        payment_method=order.payment_method,
        cargo_company=order.cargo_company,
        tracking_number=order.tracking_number,
        delivered_at=order.delivered_at,
        shipping_city=order.shipping_city,
        shipping_district=order.shipping_district,
        items=[_build_item_read(it) for it in order.items],
    )


@router.get("", response_model=Page[OrderRead])
async def list_orders(
    params: OrderFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[OrderRead]:
    """Return a paginated list of orders with their line items, sorted by order_date DESC."""
    base_query = select(Order)

    if params.status is not None:
        base_query = base_query.where(Order.status == params.status)
    if params.customer_id is not None:
        base_query = base_query.where(Order.customer_id == params.customer_id)
    if params.from_date is not None:
        from_dt = datetime.datetime.combine(
            params.from_date, datetime.time.min, tzinfo=datetime.timezone.utc
        )
        base_query = base_query.where(Order.order_date >= from_dt)
    if params.to_date is not None:
        to_dt = datetime.datetime.combine(
            params.to_date, datetime.time.max, tzinfo=datetime.timezone.utc
        )
        base_query = base_query.where(Order.order_date <= to_dt)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.options(
            selectinload(Order.items).selectinload(OrderItem.product)
        )
        .order_by(Order.order_date.desc())
        .limit(params.limit)
        .offset(params.offset)
    )
    orders = list(items_result.scalars().all())

    return Page[OrderRead](
        items=[_build_order_read(o) for o in orders],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
