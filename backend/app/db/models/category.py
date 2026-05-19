from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base, BigIntPK


class Category(Base):
    """A product category scoped to a business profile.

    Each category carries:
      - `name`: display label (e.g. "Mum", "Bilgisayar Parçası")
      - `schema_definition`: list of attribute field defs for the AI wizard's
        dynamic form. Format: {"fields": [{"key": "scent", "label": "Koku",
        "type": "string"}, ...]}.
      - `guidance_text`: a Turkish paragraph fed to the urun_listing prompt
        as a "KATEGORİ NOTU" block to steer the AI's tone and emphasis.

    Faz 3 replaces the hardcoded "if category == 'Mum'" zincir in
    urun_listing.py with this DB-driven approach.
    """

    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(BigIntPK, primary_key=True, autoincrement=True)
    business_profile_id: Mapped[int] = mapped_column(
        sa.BigInteger,
        sa.ForeignKey("business_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    schema_definition: Mapped[dict] = mapped_column(
        sa.JSON, nullable=False, default=dict
    )
    guidance_text: Mapped[str | None] = mapped_column(sa.Text, nullable=True)

    __table_args__ = (
        sa.Index("ix_categories_business_profile_id", "business_profile_id"),
        sa.Index("ix_categories_name", "name"),
        sa.UniqueConstraint(
            "business_profile_id", "name", name="uq_categories_profile_name"
        ),
    )
