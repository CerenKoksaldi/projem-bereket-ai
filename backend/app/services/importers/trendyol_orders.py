"""Trendyol sipariş listesi CSV → Order + OrderItem upsert.

Trendyol'un "Sipariş Yönetimi > Dışa Aktar" ekranından indirilen CSV'yi destekler.
Beklenen başlıklar (büyük/küçük harf farkı yok sayılır):

  Sipariş Numarası | Sipariş Tarihi | Kargo Takip Numarası | Kargo Firması |
  Alıcı | Ürün Adı | Stok Kodu | Barkod | Adet | Ürün Fiyatı |
  Sipariş Durumu | Kargo Şehri

Upsert mantığı: external_id = Sipariş Numarası.
  - Yeni sipariş ise INSERT (Order + OrderItem)
  - Mevcut sipariş ise yalnızca status + tracking_number güncellenir

Ürün eşleştirme: Stok Kodu → Product.code WHERE business_profile_id = profile_id.
  - Bulunamazsa ürün adı snapshot olarak kaydedilir, product_id = None (nullable).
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

# Trendyol sipariş durumu → iç durum eşlemesi
_STATUS_MAP: dict[str, str] = {
    "onay bekleniyor": "beklemede",
    "hazırlanıyor": "hazırlanıyor",
    "kargoya verildi": "kargoda",
    "teslim edildi": "teslim_edildi",
    "iptal edildi": "iptal",
    "iade edildi": "iade",
    "iade bekleniyor": "iade",
    "delivered": "teslim_edildi",
    "cancelled": "iptal",
    "shipped": "kargoda",
}


class TrendyolOrderImporter(BaseCSVImporter):
    SOURCE = "trendyol_orders"
    SIGNATURE_COLS = {"sipariş numarası", "ürün fiyatı", "sipariş durumu"}

    async def run(self, content: str, db: AsyncSession, profile_id: int) -> ImportResult:
        headers, rows = self._read_csv(content)

        # Ürün kodu → id haritası (bu profil için)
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

            price_cents = self._price_to_cents(self._get(row, "Ürün Fiyatı", "urun fiyati", "Fiyat"))
            quantity = self._parse_int(self._get(row, "Adet", "adet", "Miktar"), default=1)
            product_code = self._get(row, "Stok Kodu", "stok kodu", "SKU", "Barkod")
            product_name_snap = self._get(row, "Ürün Adı", "urun adi")

            # Upsert order
            existing_result = await db.execute(
                select(Order).where(
                    Order.business_profile_id == profile_id,
                    Order.external_id == ext_id,
                )
            )
            existing: Order | None = existing_result.scalar_one_or_none()

            if existing:
                existing.status = status
                tracking = self._get(row, "Kargo Takip Numarası", "kargo takip numarasi")
                if tracking:
                    existing.tracking_number = tracking
                ok += 1
                continue

            # New order
            customer_id = f"trendyol_{ext_id}"

            order = Order(
                business_profile_id=profile_id,
                external_id=ext_id,
                customer_id=customer_id,
                customer_email="",
                order_date=order_date,
                status=status,
                subtotal_cents=price_cents * quantity,
                shipping_fee_cents=0,
                discount_amount_cents=0,
                total_cents=price_cents * quantity,
                currency="TRY",
                cargo_company=self._get(row, "Kargo Firması", "kargo firmasi"),
                tracking_number=self._get(row, "Kargo Takip Numarası", "kargo takip numarasi"),
                shipping_city=self._get(row, "Kargo Şehri", "kargo sehri", "İl"),
            )

            product_id = product_map.get(product_code)
            order.items = [
                OrderItem(
                    product_id=product_id,
                    product_name_snapshot=product_name_snap or product_code,
                    quantity=quantity,
                    unit_price_cents=price_cents,
                    discount_cents=0,
                    subtotal_cents=price_cents * quantity,
                    currency="TRY",
                )
            ]
            db.add(order)
            ok += 1

        await db.flush()
        log.info("import.trendyol_orders.done", profile_id=profile_id, ok=ok, skipped=skipped)
        return ImportResult(source=self.SOURCE, rows_total=len(rows), rows_ok=ok, rows_skipped=skipped, errors=errors)
