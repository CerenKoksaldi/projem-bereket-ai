from __future__ import annotations

from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.fixed_expense import FixedExpense


class BusinessProfile(Base):
    """A merchant tenant — the active sector + business identity.

    BereketAI is sector-agnostic: every domain object (Product, Order, Review,
    ReturnItem, CompetitorProduct) carries a `business_profile_id` FK pointing
    here. The active profile is resolved per-request from the
    `X-Business-Profile-ID` HTTP header (see `app.services.active_profile`).
    """

    __tablename__ = "business_profiles"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    sector: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    category_focus: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    founded_year: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    language: Mapped[str] = mapped_column(sa.String(8), nullable=False, default="tr")
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)

    fixed_expenses: Mapped[list[FixedExpense]] = relationship(
        back_populates="business_profile",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        sa.Index("ix_business_profiles_sector", "sector"),
        sa.Index("ix_business_profiles_is_active", "is_active"),
    )
