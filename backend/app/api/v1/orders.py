import datetime
import json
import time
from collections.abc import AsyncGenerator

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import Response, StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.ai.client import stream_gemini
from app.ai.prompts.supheli_siparis import (
    DEFAULT_MAX_TOKENS as RISK_MAX_TOKENS,
    DEFAULT_TEMPERATURE as RISK_TEMP,
    build_prompt as build_risk_prompt,
)
from app.db.models.order import Order, OrderItem
from app.db.models.product import Product  # noqa: F401 — registered for selectinload
from app.db.session import get_db
from app.schemas.order import OrderFilterParams, OrderItemRead, OrderRead
from app.schemas.order_summary import OrderStatusCount, OrderSummary
from app.schemas.page import Page
from app.services.active_profile import CurrentProfileId
from app.services.groq_budget import BudgetExceededError, ensure_budget, record_usage
from app.services.sse_errors import SSEErrorCode
from app.services.pdf_generator import generate_cargo_label, generate_invoice

log = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)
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


def _sse(payload: dict) -> str:
    """Format a dict as a single SSE ``data:`` frame."""
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"


@router.get("", response_model=Page[OrderRead])
async def list_orders(
    profile_id: CurrentProfileId,
    params: OrderFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[OrderRead]:
    """Return a paginated list of orders with their line items, sorted by order_date DESC."""
    base_query = select(Order).where(Order.business_profile_id == profile_id)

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


@router.get("/summary", response_model=OrderSummary)
async def orders_summary(
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> OrderSummary:
    """Status-based counts and totals across all orders."""
    result = await db.execute(
        select(
            Order.status,
            func.count(Order.id),
            func.coalesce(func.sum(Order.total_cents), 0),
        )
        .where(Order.business_profile_id == profile_id)
        .group_by(Order.status)
    )
    rows = list(result.all())

    counts = [
        OrderStatusCount(status=str(status), count=int(count), total_cents=int(total))
        for status, count, total in rows
    ]
    total_orders = sum(c.count for c in counts)
    total_revenue = sum(c.total_cents for c in counts)

    return OrderSummary(
        total_orders=total_orders,
        counts_by_status=counts,
        total_revenue_cents=total_revenue,
    )


@router.get("/{order_id}/risk-analysis")
@limiter.limit("10/minute")
async def order_risk_analysis(
    order_id: int,
    request: Request,  # noqa: ARG001 — required by slowapi for key extraction
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Stream a Groq-powered risk analysis for a single order via SSE."""
    # Load the order with items — scoped to profile for security
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id, Order.business_profile_id == profile_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")

    # Count previous orders from this customer within this profile (exclude current order)
    count_result = await db.execute(
        select(func.count(Order.id)).where(
            Order.customer_id == order.customer_id,
            Order.business_profile_id == profile_id,
        )
    )
    customer_order_count = int(count_result.scalar_one()) - 1

    # Compute store avg basket for this profile, excluding cancelled orders
    avg_result = await db.execute(
        select(func.avg(Order.total_cents)).where(
            Order.status != "iptal",
            Order.business_profile_id == profile_id,
        )
    )
    avg_cents = float(avg_result.scalar_one() or order.total_cents)

    items_summary = ", ".join(
        f"{it.quantity}x {it.product_name_snapshot} ({it.unit_price_cents / 100:.0f} TL)"
        for it in order.items
    )

    prompt = build_risk_prompt(
        order_id=order.external_id,
        total_tl=order.total_cents / 100,
        avg_basket_tl=avg_cents / 100,
        item_count=len(order.items),
        customer_order_count=max(0, customer_order_count),
        city=order.shipping_city,
        payment_method=order.payment_method,
        status=order.status,
        items_summary=items_summary or "—",
    )

    async def generate() -> AsyncGenerator[str, None]:
        try:
            await ensure_budget()
        except BudgetExceededError as exc:
            yield _sse({"error": exc.detail, "code": SSEErrorCode.BUDGET_EXCEEDED})
            yield _sse({"done": True})
            return

        prompt_tokens = 0
        completion_tokens = 0
        t0 = time.monotonic()

        try:
            async for delta, usage in stream_gemini(
                [{"role": "user", "content": prompt}],
                max_output_tokens=RISK_MAX_TOKENS,
                temperature=RISK_TEMP,
            ):
                if delta is not None:
                    yield _sse({"delta": delta})
                if usage is not None:
                    prompt_tokens = usage["prompt_tokens"]
                    completion_tokens = usage["completion_tokens"]

        except Exception as exc:  # noqa: BLE001 — deliberate broad catch for mid-stream errors
            log.error("order_risk_analysis.groq_error", error=str(exc))
            yield _sse({"error": "Yapay zekâ bağlantısı kurulamadı. Lütfen tekrar deneyin.", "code": SSEErrorCode.UPSTREAM_ERROR})
            yield _sse({"done": True})
            return

        await record_usage(prompt_tokens, completion_tokens)
        elapsed = time.monotonic() - t0
        log.info(
            "order_risk_analysis.done",
            order_id=order_id,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            elapsed_ms=round(elapsed * 1000),
        )
        yield _sse(
            {
                "done": True,
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                },
                "elapsed_ms": round(elapsed * 1000),
            }
        )

    return StreamingResponse(generate(), media_type="text/event-stream")


@router.get("/{order_id}/invoice")
async def download_invoice(
    order_id: int,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Download a pro-forma invoice PDF for this order."""
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id, Order.business_profile_id == profile_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")

    order_dict = _build_order_read(order).model_dump(mode="json")
    pdf_bytes = generate_invoice(order_dict)
    filename = f"fatura_{order.external_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{order_id}/cargo-label")
async def download_cargo_label(
    order_id: int,
    profile_id: CurrentProfileId,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Download a cargo label PDF for this order."""
    result = await db.execute(
        select(Order)
        .where(Order.id == order_id, Order.business_profile_id == profile_id)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
    )
    order = result.scalar_one_or_none()
    if order is None:
        raise HTTPException(status_code=404, detail="Sipariş bulunamadı.")

    order_dict = _build_order_read(order).model_dump(mode="json")
    pdf_bytes = generate_cargo_label(order_dict)
    filename = f"kargo_{order.external_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
