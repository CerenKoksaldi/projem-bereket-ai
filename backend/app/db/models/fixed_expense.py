from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.business_profile import BusinessProfile


class FixedExpense(Base):
    """A recurring monthly fixed cost (kira, elektrik, internet) for a tenant.

    Used by the finance module to compute net profit after fixed expenses.
    """

    __tablename__ = "fixed_expenses"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    monthly_amount_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)

    business_profile: Mapped[BusinessProfile] = relationship(
        back_populates="fixed_expenses"
    )

    __table_args__ = (
        sa.Index("ix_fixed_expenses_business_profile_id", "business_profile_id"),
        sa.Index("ix_fixed_expenses_is_active", "is_active"),
    )
