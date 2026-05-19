from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.order import Order
    from app.db.models.product import Product


class ReturnItem(Base):
    """A customer return event tied to a single product within an order."""

    __tablename__ = "returns"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id"),
        nullable=False,
    )
    # external_id: unique index in __table_args__
    external_id: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    # order_id, product_id, customer_id, return_date, reason_code,
    # refund_status, customer_sentiment: indexes in __table_args__
    order_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("orders.id"), nullable=False
    )
    product_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("products.id"), nullable=False
    )
    customer_id: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    return_date: Mapped[datetime.date] = mapped_column(sa.Date, nullable=False)
    reason_code: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    reason_detail: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    quantity_returned: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    refund_amount_cents: Mapped[int] = mapped_column(sa.BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(3), nullable=False, default="TRY")
    refund_method: Mapped[str | None] = mapped_column(sa.String(32), nullable=True)
    refund_status: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    customer_sentiment: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    resolved_at: Mapped[datetime.date | None] = mapped_column(sa.Date, nullable=True)

    order: Mapped[Order] = relationship(back_populates="returns")
    product: Mapped[Product] = relationship(back_populates="returns")

    __table_args__ = (
        sa.Index("ix_returns_external_id", "external_id", unique=True),
        sa.Index("ix_returns_order_id", "order_id"),
        sa.Index("ix_returns_product_id", "product_id"),
        sa.Index("ix_returns_customer_id", "customer_id"),
        sa.Index("ix_returns_return_date", "return_date"),
        sa.Index("ix_returns_reason_code", "reason_code"),
        sa.Index("ix_returns_refund_status", "refund_status"),
        sa.Index("ix_returns_customer_sentiment", "customer_sentiment"),
        sa.Index("ix_returns_business_profile_id", "business_profile_id"),
    )

    @property
    def order_external_id(self) -> str | None:
        """Denormalized external_id of the parent order for API response convenience."""
        if self.order is not None:
            return self.order.external_id
        return None

    @property
    def product_code(self) -> str | None:
        """Denormalized product code for API response convenience."""
        if self.product is not None:
            return self.product.code
        return None
