from __future__ import annotations

import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base, BigIntPK


class CompetitorProduct(Base):
    """An observed competitor listing (seeded, not scraped in v1)."""

    __tablename__ = "competitor_products"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id"),
        nullable=False,
    )
    # source_site, category, scent: indexes declared in __table_args__ only
    source_site: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    product_name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    price_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    scent: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    materials: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    rating_avg: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    rating_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    stock_quantity: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    category: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    observed_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )

    __table_args__ = (
        # All indexes here only — no index=True on columns above
        sa.Index("ix_competitor_products_source_site", "source_site"),
        sa.Index("ix_competitor_products_category", "category"),
        sa.Index("ix_competitor_products_scent", "scent"),
        sa.Index("ix_competitor_products_business_profile_id", "business_profile_id"),
    )
