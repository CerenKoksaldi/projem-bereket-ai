from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.order import OrderItem
    from app.db.models.return_item import ReturnItem
    from app.db.models.review import Review


class Product(Base):
    """A single SKU offered by a tenant business profile.

    Scoped per `business_profile_id` — the active profile is resolved at the
    request layer via the `X-Business-Profile-ID` header.
    """

    __tablename__ = "products"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id"),
        nullable=False,
    )
    # code: unique index declared in __table_args__ — do NOT also set index=True here
    code: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    # category, is_active, is_bestseller: indexes declared in __table_args__
    category: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    subcategory: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    weight_grams: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    price_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    cost_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")
    stock_quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    materials: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    is_vegan: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    is_handmade: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    short_description: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    long_description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    seo_keywords: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    images: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    rating_avg: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    rating_count: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    created_at: Mapped[datetime.date] = mapped_column(sa.Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=True)
    is_bestseller: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    tags: Mapped[list] = mapped_column(sa.JSON, nullable=False, default=list)
    # Faz 2: Sektör-agnostik özellikler JSON sözlüğü.
    # Mum ürünleri: {"scent": "vanilya", "burn_time_hours": 30,
    #                "dimensions": {"diameter_cm": 10, "height_cm": 6}}
    # Elektronik: {"ram_gb": 16, "watt": 65, "color": "siyah"}
    # Şema (kategori başına alan tanımları) Faz 3'te Category.schema_definition
    # tablosuna taşınacak; Faz 2'de dict serbest formatta.
    attributes: Mapped[dict] = mapped_column(sa.JSON, nullable=False, default=dict)

    # Inbound relationships — resolved at runtime; TYPE_CHECKING imports satisfy the IDE
    order_items: Mapped[list[OrderItem]] = relationship(back_populates="product")
    returns: Mapped[list[ReturnItem]] = relationship(back_populates="product")
    reviews: Mapped[list[Review]] = relationship(back_populates="product")

    __table_args__ = (
        # All indexes defined here only — not duplicated with index=True on columns above
        sa.Index("ix_products_code", "code", unique=True),
        sa.Index("ix_products_category", "category"),
        sa.Index("ix_products_is_active", "is_active"),
        sa.Index("ix_products_is_bestseller", "is_bestseller"),
        sa.Index("ix_products_business_profile_id", "business_profile_id"),
    )
