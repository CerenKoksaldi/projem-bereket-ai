"""Marketplace (Pazaryeri) ORM models.

Represents mock integrations for Trendyol, Hepsiburada, and N11.
"""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.product import Product


class MarketplaceAccount(Base):
    """A KOBI's marketplace seller account (3 platforms mocked)."""

    __tablename__ = "marketplace_accounts"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    code: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    commission_rate: Mapped[float] = mapped_column(sa.Float, nullable=False)
    color_hex: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    logo_url: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    is_connected: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    last_sync_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )

    listings: Mapped[list[MarketplaceListing]] = relationship(
        back_populates="marketplace",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    __table_args__ = (
        sa.Index("ix_marketplace_accounts_code", "code", unique=True),
    )


class MarketplaceListing(Base):
    """A single product's listing on a specific marketplace."""

    __tablename__ = "marketplace_listings"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    marketplace_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("marketplace_accounts.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("products.id"),
        nullable=False,
    )
    external_listing_id: Mapped[str] = mapped_column(
        sa.String(64), nullable=False, unique=True
    )
    listing_price_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    listing_stock: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, default="active")
    sale_count_30d: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    view_count_30d: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    last_updated_at: Mapped[datetime.datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False
    )

    marketplace: Mapped[MarketplaceAccount] = relationship(back_populates="listings")
    product: Mapped[Product] = relationship()

    __table_args__ = (
        sa.Index("ix_marketplace_listings_marketplace_id", "marketplace_id"),
        sa.Index("ix_marketplace_listings_product_id", "product_id"),
        sa.Index("ix_marketplace_listings_external_id", "external_listing_id", unique=True),
        sa.Index("ix_marketplace_listings_status", "status"),
    )
