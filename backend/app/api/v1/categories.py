"""Category endpoints — sector-agnostic category list for the active profile.

GET /api/v1/categories       — list categories scoped to the active profile
"""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from app.db.models.category import Category
from app.db.session import DbSession
from app.schemas.category import CategoryRead
from app.services.active_profile import CurrentProfileId

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
async def list_categories(
    profile_id: CurrentProfileId,
    db: DbSession,
) -> list[CategoryRead]:
    """Return the active profile's categories (frontend wizard data source)."""
    result = await db.execute(
        select(Category)
        .where(Category.business_profile_id == profile_id)
        .order_by(Category.id.asc())
    )
    return [CategoryRead.model_validate(c) for c in result.scalars().all()]
