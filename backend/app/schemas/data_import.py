"""Schemas for CSV import endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportResult(BaseModel):
    source: str
    rows_total: int
    rows_ok: int
    rows_skipped: int
    errors: list[ImportRowError]


# Supported import sources — used in the upload endpoint's `source` query param.
ImportSource = Literal[
    "trendyol_products",
    "trendyol_orders",
    "hepsiburada_products",
    "hepsiburada_orders",
]
