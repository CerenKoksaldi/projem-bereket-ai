from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product
from app.db.session import get_db
from app.schemas.page import Page
from app.schemas.product import ProductFilterParams, ProductRead

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
async def list_products(
    params: ProductFilterParams = Depends(),
    db: AsyncSession = Depends(get_db),
) -> Page[ProductRead]:
    """Return a paginated list of products, sorted by code ASC."""
    base_query = select(Product)

    if params.category is not None:
        base_query = base_query.where(Product.category == params.category)
    if params.is_active is not None:
        base_query = base_query.where(Product.is_active == params.is_active)
    if params.is_bestseller is not None:
        base_query = base_query.where(Product.is_bestseller == params.is_bestseller)

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total: int = count_result.scalar_one()

    items_result = await db.execute(
        base_query.order_by(Product.code.asc()).limit(params.limit).offset(params.offset)
    )
    items = list(items_result.scalars().all())

    return Page[ProductRead](
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        limit=params.limit,
        offset=params.offset,
    )
