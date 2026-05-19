"""Hepsiburada ürün listesi CSV → Product upsert.

Hepsiburada Merchant Portal'dan indirilen ürün CSV/Excel'ini destekler.
Beklenen başlıklar (büyük/küçük harf farkı yok sayılır):

  Ürün Adı | Satıcı Stok Kodu (SKU) | Hepsiburada SKU |
  Kategori | Stok Adedi | Satış Fiyatı | Liste Fiyatı | Durum

Upsert mantığı: (business_profile_id, code) çifti üzerinden.
  Trendyol parser ile aynı strateji — fiyat + stok güncellenir.
"""

from __future__ import annotations

import structlog
from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product
from app.schemas.data_import import ImportResult, ImportRowError

from .base import BaseCSVImporter

log = structlog.get_logger()

_ACTIVE_STATUS = {"aktif", "yayında", "satışta", "evet", "true", "1", "active"}


class HepsiburadaProductImporter(BaseCSVImporter):
    SOURCE = "hepsiburada_products"
    SIGNATURE_COLS = {"satıcı stok kodu (sku)", "hepsiburada sku"}

    async def run(self, content: str, db: AsyncSession, profile_id: int) -> ImportResult:
        headers, rows = self._read_csv(content)
        errors: list[ImportRowError] = []
        ok = 0
        skipped = 0

        for idx, row in enumerate(rows, start=2):
            code = self._get(row, "Satıcı Stok Kodu (SKU)", "Satıcı SKU", "SKU", "satici stok kodu")
            if not code:
                errors.append(ImportRowError(row=idx, message="Satıcı Stok Kodu boş — satır atlandı."))
                skipped += 1
                continue

            name = self._get(row, "Ürün Adı", "urun adi")
            if not name:
                errors.append(ImportRowError(row=idx, message=f"[{code}] Ürün Adı boş — satır atlandı."))
                skipped += 1
                continue

            price_cents = self._price_to_cents(
                self._get(row, "Satış Fiyatı", "Satış Fiyatı (Alışverişçiye Gösterilen)", "Fiyat")
            )
            stock = self._parse_int(self._get(row, "Stok Adedi", "Stok", "stok adedi"))
            category = self._get(row, "Kategori", "Kategori Adı") or "Genel"
            status_raw = self._get(row, "Durum", "Ürün Durumu").lower()
            is_active = status_raw in _ACTIVE_STATUS if status_raw else True
            hb_sku = self._get(row, "Hepsiburada SKU", "HB SKU")

            result = await db.execute(
                select(Product).where(
                    Product.business_profile_id == profile_id,
                    Product.code == code,
                )
            )
            existing: Product | None = result.scalar_one_or_none()

            if existing:
                existing.price_cents = price_cents or existing.price_cents
                existing.stock_quantity = stock
                existing.is_active = is_active
            else:
                db.add(
                    Product(
                        business_profile_id=profile_id,
                        code=code,
                        name=name,
                        category=category,
                        subcategory=None,
                        price_cents=price_cents,
                        cost_cents=0,
                        currency="TRY",
                        stock_quantity=stock,
                        materials=[],
                        is_vegan=False,
                        is_handmade=False,
                        is_active=is_active,
                        is_bestseller=False,
                        images=[],
                        seo_keywords=[],
                        tags=[],
                        created_at=date.today(),
                        attributes={"hepsiburada_sku": hb_sku},
                    )
                )

            ok += 1

        await db.flush()
        log.info("import.hepsiburada_products.done", profile_id=profile_id, ok=ok, skipped=skipped)
        return ImportResult(source=self.SOURCE, rows_total=len(rows), rows_ok=ok, rows_skipped=skipped, errors=errors)
