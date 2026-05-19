"""Hepsiburada sipariş listesi CSV → Order + OrderItem upsert.

Hepsiburada Merchant Portal'dan indirilen sipariş CSV'sini destekler.
Beklenen başlıklar (büyük/küçük harf farkı yok sayılır):

  Sipariş Numarası | Sipariş Tarihi | Ürün Adı | Satıcı Stok Kodu |
  Miktar | Birim Fiyat | Sipariş Toplam Tutarı | Sipariş Durumu | Alıcı İl
"""

from __future__ import annotations

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.schemas.data_import import ImportResult, ImportRowError

from .base import BaseCSVImporter

log = structlog.get_logger()

_STATUS_MAP: dict[str, str] = {
    "siparişiniz alındı": "beklemede",
    "hazırlanıyor": "hazırlanıyor",
    "kargoya verildi": "kargoda",
    "kargoda": "kargoda",
    "teslim edildi": "teslim_edildi",
    "iptal edildi": "iptal",
    "iade talep edildi": "iade",
    "iade tamamlandı": "iade",
}


class HepsiburadaOrderImporter(BaseCSVImporter):
    SOURCE = "hepsiburada_orders"
    SIGNATURE_COLS = {"sipariş numarası", "birim fiyat", "sipariş durumu"}

    async def run(self, content: str, db: AsyncSession, profile_id: int) -> ImportResult:
        headers, rows = self._read_csv(content)

        product_result = await db.execute(
            select(Product.code, Product.id).where(Product.business_profile_id == profile_id)
        )
        product_map: dict[str, int] = {code: pid for code, pid in product_result.all()}

        errors: list[ImportRowError] = []
        ok = 0
        skipped = 0

        for idx, row in enumerate(rows, start=2):
            ext_id = self._get(row, "Sipariş Numarası", "siparis numarasi")
            if not ext_id:
                errors.append(ImportRowError(row=idx, message="Sipariş Numarası boş — satır atlandı."))
                skipped += 1
                continue

            order_date = self._parse_date(self._get(row, "Sipariş Tarihi", "siparis tarihi"))
            if order_date is None:
                errors.append(ImportRowError(row=idx, message=f"[{ext_id}] Sipariş Tarihi okunamadı — satır atlandı."))
                skipped += 1
                continue

            status_raw = self._get(row, "Sipariş Durumu", "siparis durumu").lower()
            status = _STATUS_MAP.get(status_raw, "beklemede")

            unit_price_cents = self._price_to_cents(self._get(row, "Birim Fiyat", "birim fiyat"))
            total_cents = self._price_to_cents(
                self._get(row, "Sipariş Toplam Tutarı", "toplam tutar", "Toplam")
            ) or unit_price_cents
            quantity = self._parse_int(self._get(row, "Miktar", "Adet", "miktar"), default=1)
            product_code = self._get(row, "Satıcı Stok Kodu", "satici stok kodu", "SKU")
            product_name_snap = self._get(row, "Ürün Adı", "urun adi")

            existing_result = await db.execute(
                select(Order).where(
                    Order.business_profile_id == profile_id,
                    Order.external_id == ext_id,
                )
            )
            existing: Order | None = existing_result.scalar_one_or_none()

            if existing:
                existing.status = status
                ok += 1
                continue

            order = Order(
                business_profile_id=profile_id,
                external_id=ext_id,
                customer_id=f"hb_{ext_id}",
                customer_email="",
                order_date=order_date,
                status=status,
                subtotal_cents=total_cents,
                shipping_fee_cents=0,
                discount_amount_cents=0,
                total_cents=total_cents,
                currency="TRY",
                shipping_city=self._get(row, "Alıcı İl", "alici il", "İl", "Şehir"),
            )

            product_id = product_map.get(product_code)
            order.items = [
                OrderItem(
                    product_id=product_id,
                    product_name_snapshot=product_name_snap or product_code,
                    quantity=quantity,
                    unit_price_cents=unit_price_cents,
                    discount_cents=0,
                    subtotal_cents=unit_price_cents * quantity,
                    currency="TRY",
                )
            ]
            db.add(order)
            ok += 1

        await db.flush()
        log.info("import.hepsiburada_orders.done", profile_id=profile_id, ok=ok, skipped=skipped)
        return ImportResult(source=self.SOURCE, rows_total=len(rows), rows_ok=ok, rows_skipped=skipped, errors=errors)
