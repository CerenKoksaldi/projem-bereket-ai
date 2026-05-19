"""Base class for all CSV importers.

Every importer implements:
- SOURCE          — unique identifier string, e.g. "trendyol_products"
- SIGNATURE_COLS  — set of column headers that identify this CSV format
- detect()        — returns True if the given headers match this format
- run()           — parses and upserts rows; returns ImportResult
"""

from __future__ import annotations

import csv
import io
import re
from abc import ABC, abstractmethod
from datetime import date, datetime
from typing import ClassVar

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.data_import import ImportResult, ImportRowError

log = structlog.get_logger()


class BaseCSVImporter(ABC):
    SOURCE: ClassVar[str]
    SIGNATURE_COLS: ClassVar[set[str]]  # subset of headers that uniquely identifies the format

    # ------------------------------------------------------------------
    # Format detection
    # ------------------------------------------------------------------

    @classmethod
    def detect(cls, headers: list[str]) -> bool:
        """Return True if every SIGNATURE_COL is present in the headers."""
        normalised = {h.strip().lower() for h in headers}
        return all(sig.lower() in normalised for sig in cls.SIGNATURE_COLS)

    # ------------------------------------------------------------------
    # Type-coercion helpers (shared by all importers)
    # ------------------------------------------------------------------

    @staticmethod
    def _price_to_cents(raw: str) -> int:
        """Parse Turkish TL string to integer cents.

        Handles formats: "1.299,90"  "1299.90"  "1299,90"  "1299"
        """
        raw = raw.strip().replace(" ", "").replace("TL", "").replace("₺", "")
        if not raw:
            return 0
        # If both . and , present: assume . = thousands sep, , = decimal sep
        if "." in raw and "," in raw:
            raw = raw.replace(".", "").replace(",", ".")
        elif "," in raw:
            # Lone comma — could be decimal separator
            raw = raw.replace(",", ".")
        try:
            return round(float(raw) * 100)
        except ValueError:
            return 0

    @staticmethod
    def _parse_int(raw: str, default: int = 0) -> int:
        raw = raw.strip().replace(".", "").replace(",", "")
        try:
            return int(float(raw))
        except ValueError:
            return default

    @staticmethod
    def _parse_date(raw: str) -> datetime | None:
        """Try common Trendyol/Hepsiburada date formats."""
        raw = raw.strip()
        if not raw:
            return None
        for fmt in (
            "%d.%m.%Y %H:%M",
            "%d.%m.%Y %H:%M:%S",
            "%d.%m.%Y",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d",
        ):
            try:
                return datetime.strptime(raw, fmt)
            except ValueError:
                continue
        return None

    @staticmethod
    def _slug(raw: str) -> str:
        """Lowercase + collapse whitespace — used for case-insensitive field lookup."""
        return re.sub(r"\s+", " ", raw.strip().lower())

    @classmethod
    def _get(cls, row: dict[str, str], *keys: str, default: str = "") -> str:
        """Case-insensitive column lookup — tries each key in order."""
        row_lower = {k.strip().lower(): v for k, v in row.items()}
        for key in keys:
            val = row_lower.get(key.strip().lower())
            if val is not None:
                return val.strip()
        return default

    # ------------------------------------------------------------------
    # CSV parsing
    # ------------------------------------------------------------------

    @staticmethod
    def _read_csv(content: str) -> tuple[list[str], list[dict[str, str]]]:
        """Parse CSV bytes into (headers, rows). Handles BOM and semicolon delimiters."""
        # Strip BOM if present
        content = content.lstrip("﻿")
        # Sniff delimiter
        sample = content[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(io.StringIO(content), dialect=dialect)
        headers = list(reader.fieldnames or [])
        rows = list(reader)
        return headers, rows

    # ------------------------------------------------------------------
    # Abstract interface
    # ------------------------------------------------------------------

    @abstractmethod
    async def run(
        self,
        content: str,
        db: AsyncSession,
        profile_id: int,
    ) -> ImportResult:
        """Parse all rows and upsert to DB. Return summary."""
        ...
