from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.product import Product
    from app.db.models.return_item import ReturnItem


class Order(Base):
    """A customer purchase event."""

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id"),
        nullable=False,
    )
    # external_id: unique index declared in __table_args__
    external_id: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    # customer_id, order_date, status: indexes in __table_args__
    customer_id: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    customer_email: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    order_date: Mapped[datetime.datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    subtotal_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    shipping_fee_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    discount_code: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    discount_amount_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    total_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")
    payment_method: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    cargo_company: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    tracking_number: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    delivered_at: Mapped[datetime.datetime | None] = mapped_column(
        sa.DateTime(timezone=True), nullable=True
    )
    shipping_city: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    shipping_district: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)

    items: Mapped[list[OrderItem]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    returns: Mapped[list[ReturnItem]] = relationship(back_populates="order")

    __table_args__ = (
        sa.Index("ix_orders_external_id", "external_id", unique=True),
        sa.Index("ix_orders_customer_id", "customer_id"),
        sa.Index("ix_orders_order_date", "order_date"),
        sa.Index("ix_orders_status", "status"),
        sa.Index("ix_orders_business_profile_id", "business_profile_id"),
    )


class OrderItem(Base):
    """A single line item within a customer order."""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    # order_id, product_id: indexes in __table_args__
    order_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("products.id"),
        nullable=False,
    )
    product_name_snapshot: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    unit_price_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    discount_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0)
    subtotal_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(back_populates="order_items")

    __table_args__ = (
        sa.Index("ix_order_items_order_id", "order_id"),
        sa.Index("ix_order_items_product_id", "product_id"),
    )

    @property
    def product_code(self) -> str | None:
        """Convenience property: exposes the related product's code for serialization."""
        if self.product is not None:
            return self.product.code
        return None
