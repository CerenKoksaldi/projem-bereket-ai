"""Trendyol ürün listesi CSV → Product upsert.

Trendyol'un "Ürün Listesi" ekranından indirilen Excel/CSV dosyasını destekler.
Beklenen başlıklar (büyük/küçük harf ve boşluk farkı yok sayılır):

  Ürün Adı | Stok Kodu | Barkod | Kategori Adı | Satış Fiyatı |
  Liste Fiyatı | Stok Adedi | Ürün Görünürlüğü | Onay Durumu

Upsert mantığı: (business_profile_id, code) çifti üzerinden.
  - Kayıt yoksa INSERT
  - Kayıt varsa fiyat + stok güncelle (name, category değiştirme — kullanıcı bunları
    manuel düzenlemiş olabilir)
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

# Trendyol'da görünürlük/onay değerleri
_ACTIVE_VISIBILITY = {"aktif", "görünür", "yayında", "evet", "true", "1"}


class TrendyolProductImporter(BaseCSVImporter):
    SOURCE = "trendyol_products"

    # Bu sütunlardan en az biri var ise Trendyol ürün CSV'si olarak kabul edilir.
    SIGNATURE_COLS = {"stok kodu", "satış fiyatı", "stok adedi"}

    async def run(self, content: str, db: AsyncSession, profile_id: int) -> ImportResult:
        headers, rows = self._read_csv(content)
        errors: list[ImportRowError] = []
        ok = 0
        skipped = 0

        for idx, row in enumerate(rows, start=2):  # row 1 = header
            code = self._get(row, "Stok Kodu", "stok kodu", "SKU")
            if not code:
                errors.append(ImportRowError(row=idx, message="Stok Kodu boş — satır atlandı."))
                skipped += 1
                continue

            name = self._get(row, "Ürün Adı", "urun adi", "ürün adı")
            if not name:
                errors.append(ImportRowError(row=idx, message=f"[{code}] Ürün Adı boş — satır atlandı."))
                skipped += 1
                continue

            price_raw = self._get(row, "Satış Fiyatı", "satis fiyati", "Fiyat")
            price_cents = self._price_to_cents(price_raw)
            stock_raw = self._get(row, "Stok Adedi", "stok miktarı", "Stok")
            stock = self._parse_int(stock_raw)
            category = self._get(row, "Kategori Adı", "Kategori", "kategori") or "Genel"
            visibility_raw = self._get(row, "Ürün Görünürlüğü", "Onay Durumu", "Durum").lower()
            is_active = visibility_raw in _ACTIVE_VISIBILITY if visibility_raw else True

            # Upsert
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
                        cost_cents=0,  # Trendyol maliyet vermez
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
                        attributes={
                            "barkod": self._get(row, "Barkod", "barkod"),
                            "liste_fiyati_cents": self._price_to_cents(
                                self._get(row, "Liste Fiyatı", "liste fiyati")
                            ),
                        },
                    )
                )

            ok += 1

        await db.flush()
        log.info("import.trendyol_products.done", profile_id=profile_id, ok=ok, skipped=skipped)
        return ImportResult(source=self.SOURCE, rows_total=len(rows), rows_ok=ok, rows_skipped=skipped, errors=errors)
