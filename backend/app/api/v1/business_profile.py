"""Business profile endpoints.

GET /api/v1/business-profile          — active profile (resolved by X-Business-Profile-ID)
GET /api/v1/business-profile/expenses — fixed monthly expenses for active profile
GET /api/v1/business-profile/list     — all active profiles (for switcher dropdown)
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db.models.business_profile import BusinessProfile
from app.db.models.fixed_expense import FixedExpense
from app.db.session import DbSession
from app.schemas.business_profile import (
    BusinessProfileExpenses,
    BusinessProfileRead,
    FixedExpenseRead,
)
from app.services.active_profile import CurrentProfileId

router = APIRouter(prefix="/business-profile", tags=["business-profile"])


@router.get("/list", response_model=list[BusinessProfileRead])
async def list_profiles(db: DbSession) -> list[BusinessProfileRead]:
    """Return all active profiles, ordered by id ASC.

    Note: this endpoint is intentionally NOT scoped by the active profile —
    the frontend switcher needs to see every available tenant.
    """
    result = await db.execute(
        select(BusinessProfile)
        .where(BusinessProfile.is_active == True)  # noqa: E712
        .order_by(BusinessProfile.id.asc())
    )
    return [BusinessProfileRead.model_validate(p) for p in result.scalars().all()]


@router.get("", response_model=BusinessProfileRead)
async def get_business_profile(
    profile_id: CurrentProfileId,
    db: DbSession,
) -> BusinessProfileRead:
    """Return the active business profile."""
    result = await db.execute(
        select(BusinessProfile).where(BusinessProfile.id == profile_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="İşletme profili bulunamadı.")
    return BusinessProfileRead.model_validate(profile)


@router.get("/expenses", response_model=BusinessProfileExpenses)
async def list_expenses(
    profile_id: CurrentProfileId,
    db: DbSession,
) -> BusinessProfileExpenses:
    """List the active profile's fixed monthly expenses + total."""
    result = await db.execute(
        select(FixedExpense)
        .where(
            FixedExpense.business_profile_id == profile_id,
            FixedExpense.is_active == True,  # noqa: E712
        )
        .order_by(FixedExpense.id.asc())
    )
    expenses = list(result.scalars().all())
    items = [FixedExpenseRead.model_validate(e) for e in expenses]
    total = sum(e.monthly_amount_cents for e in expenses)
    return BusinessProfileExpenses(expenses=items, total_monthly_cents=total)
