"""Pydantic schemas for the per-product AI Yorum Özeti card."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["ok", "insufficient_data"]


class YorumAnalizResult(BaseModel):
    """Response shape for /reviews/product/{id}/ai-analysis."""

    product_id: int
    status: Status = Field(
        description=(
            "'ok' = AI-generated chronic-issue summary is present; "
            "'insufficient_data' = fewer than the minimum number of "
            "reviews in the analysis window."
        )
    )
    review_count: int = Field(description="Reviews considered in the analysis window.")
    text: str | None = Field(
        default=None,
        description="The 2-sentence AI summary. None when status='insufficient_data'.",
    )
    complaint_counts: dict[str, int] = Field(
        default_factory=dict,
        description="Counts of non-null complaint categories within the window.",
    )
