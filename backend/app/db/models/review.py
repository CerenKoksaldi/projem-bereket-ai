from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base, BigIntPK

if TYPE_CHECKING:
    from app.db.models.product import Product


class Review(Base):
    """A product review with a pre-extracted sentiment label."""

    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id"),
        nullable=False,
    )
    # external_id: unique index in __table_args__
    external_id: Mapped[str] = mapped_column(sa.String(32), nullable=False, unique=True)
    # product_id, rating, sentiment, date: indexes in __table_args__
    product_id: Mapped[int] = mapped_column(
        sa.BigInteger, sa.ForeignKey("products.id"), nullable=False
    )
    customer_id: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    customer_name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    rating: Mapped[int] = mapped_column(
        sa.Integer,
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating"),
        nullable=False,
    )
    title: Mapped[str | None] = mapped_column(sa.String(255), nullable=True)
    body: Mapped[str] = mapped_column(sa.Text, nullable=False)
    sentiment: Mapped[str] = mapped_column(sa.String(16), nullable=False)
    verified_purchase: Mapped[bool] = mapped_column(sa.Boolean, nullable=False, default=False)
    helpful_votes: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=0)
    date: Mapped[datetime.date] = mapped_column(sa.Date, nullable=False)
    reply_from_seller: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    complaint_category: Mapped[str | None] = mapped_column(
        sa.String(20), nullable=True
    )

    product: Mapped[Product] = relationship(back_populates="reviews")

    __table_args__ = (
        sa.Index("ix_reviews_external_id", "external_id", unique=True),
        sa.Index("ix_reviews_product_id", "product_id"),
        sa.Index("ix_reviews_rating", "rating"),
        sa.Index("ix_reviews_sentiment", "sentiment"),
        sa.Index("ix_reviews_date", "date"),
        sa.Index("ix_reviews_complaint_category", "complaint_category"),
        sa.Index("ix_reviews_business_profile_id", "business_profile_id"),
    )

    @property
    def product_code(self) -> str | None:
        """Denormalized product code for API response convenience."""
        if self.product is not None:
            return self.product.code
        return None
