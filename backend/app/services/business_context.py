"""Business context service.

Assembles a stable Turkish bullet-block summarising the current DB state for
injection into the Strateji Odası system prompt.  Side-effect-free: no INSERT,
no UPDATE — only SELECTs.

Caching strategy (§6.2 of spec 0002):
    cache_key = sha256(
        f"{max_order_id}:{max_review_id}:{max_return_id}:{products_count}:{date_utc}"
    ).hexdigest()

The in-process cache is an ``OrderedDict`` capped at 8 entries (LRU).
The cache self-invalidates after ``/demo/reset`` because max IDs collapse back
to 1, 2, 3 … after re-seed.  ``clear_cache()`` is also exposed for an explicit
purge call from the reset handler.
"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from datetime import UTC, datetime, timedelta

import structlog
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.order import Order, OrderItem
from app.db.models.product import Product
from app.db.models.return_item import ReturnItem
from app.db.models.review import Review

log = structlog.get_logger()

# ---------------------------------------------------------------------------
# Response model
# ---------------------------------------------------------------------------


class BusinessContext(BaseModel):
    text: str
    cache_key: str


# ---------------------------------------------------------------------------
# In-process LRU cache (max 8 entries)
# ---------------------------------------------------------------------------

_cache: OrderedDict[str, BusinessContext] = OrderedDict()
_CACHE_MAX = 8


def clear_cache() -> None:
    """Explicitly purge the in-process cache.

    Called by ``POST /api/v1/demo/reset`` for cleanliness; correctness does
    not depend on it (the cache key changes after re-seed anyway).
    """
    _cache.clear()
    log.info("business_context.cache_cleared")


# ---------------------------------------------------------------------------
# Money formatting helper
# ---------------------------------------------------------------------------


def _format_tl(cents: int) -> str:
    """Convert integer cents to a Turkish-formatted TL string.

    Turkish convention uses a period as thousands separator and a comma as the
    decimal separator, e.g. 1234567 cents → '12.345,67'.
    """
    tl = cents / 100
    # Format with US grouping then swap separators for Turkish convention.
    us_formatted = f"{tl:,.2f}"  # e.g. "12,345.67"
    return us_formatted.replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------------------
# Cache-key computation
# ---------------------------------------------------------------------------


async def _compute_cache_key(db: AsyncSession, date_utc: str, profile_id: int) -> str:
    """Compute the cache key from cheap index-lookup aggregates."""
    max_order_id_row = await db.execute(
        select(func.max(Order.id)).where(Order.business_profile_id == profile_id)
    )
    max_review_id_row = await db.execute(
        select(func.max(Review.id)).where(Review.business_profile_id == profile_id)
    )
    max_return_id_row = await db.execute(
        select(func.max(ReturnItem.id)).where(ReturnItem.business_profile_id == profile_id)
    )
    products_count_row = await db.execute(
        select(func.count()).select_from(Product).where(Product.business_profile_id == profile_id)
    )

    max_order_id = max_order_id_row.scalar_one_or_none()
    max_review_id = max_review_id_row.scalar_one_or_none()
    max_return_id = max_return_id_row.scalar_one_or_none()
    products_count = products_count_row.scalar_one()

    raw = (
        f"{profile_id}"
        f":{max_order_id if max_order_id is not None else 'none'}"
        f":{max_review_id if max_review_id is not None else 'none'}"
        f":{max_return_id if max_return_id is not None else 'none'}"
        f":{products_count}"
        f":{date_utc}"
    )
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Context block assembly
# ---------------------------------------------------------------------------


async def _assemble_text(db: AsyncSession, now_utc: datetime, profile_id: int) -> str:  # noqa: PLR0914
    """Run the DB queries and render the Turkish bullet block."""
    seven_days_ago = now_utc - timedelta(days=7)
    lines: list[str] = []

    # ------------------------------------------------------------------
    # 1. Ürün portföyü özeti
    # Spec §6.1: top 5 ordered by stock_quantity DESC, is_bestseller DESC, code ASC
    # ------------------------------------------------------------------
    top_products_result = await db.execute(
        select(Product)
        .where(Product.is_active == True, Product.business_profile_id == profile_id)  # noqa: E712
        .order_by(
            Product.stock_quantity.desc(),
            Product.is_bestseller.desc(),
            Product.code.asc(),
        )
        .limit(5)
    )
    top_products = top_products_result.scalars().all()

    active_count_result = await db.execute(
        select(func.count()).select_from(Product).where(
            Product.is_active == True, Product.business_profile_id == profile_id  # noqa: E712
        )
    )
    active_count = active_count_result.scalar_one()

    low_stock_count_result = await db.execute(
        select(func.count())
        .select_from(Product)
        .where(Product.is_active == True, Product.business_profile_id == profile_id, Product.stock_quantity < 15)  # noqa: E712
    )
    low_stock_count = low_stock_count_result.scalar_one()

    lines.append("ÜRÜN PORTFÖYÜ:")
    for p in top_products:
        bestseller_tag = ", ÇOK SATAN" if p.is_bestseller else ""
        price_str = _format_tl(p.price_cents)
        lines.append(
            f"- {p.code}: {p.name} — fiyat {price_str} TL, stok {p.stock_quantity} adet{bestseller_tag}"
        )
    lines.append(
        f"- Toplam aktif ürün: {active_count}, kritik stok altı (15 adet): {low_stock_count}"
    )

    # ------------------------------------------------------------------
    # 2. Son 7 günün siparişleri
    # Spec §6.1: count, total revenue, top-selling SKU by quantity
    # ------------------------------------------------------------------
    lines.append("\nSON 7 GÜNÜN SİPARİŞLERİ:")

    recent_orders_result = await db.execute(
        select(func.count(), func.sum(Order.total_cents))
        .select_from(Order)
        .where(Order.order_date >= seven_days_ago, Order.business_profile_id == profile_id)
    )
    recent_row = recent_orders_result.one()
    recent_count = recent_row[0] or 0
    recent_revenue_cents = recent_row[1] or 0

    if recent_count == 0:
        lines.append("- Son 7 günde sipariş kaydı yok.")
    else:
        lines.append(f"- Sipariş sayısı: {recent_count}")
        lines.append(f"- Toplam ciro: {_format_tl(recent_revenue_cents)} TL")

        # Top-selling SKU in last 7 days: join order_items → orders, filter by date
        top_sku_result = await db.execute(
            select(Product.code, Product.name, func.sum(OrderItem.quantity).label("qty"))
            .join(OrderItem, OrderItem.product_id == Product.id)
            .join(Order, Order.id == OrderItem.order_id)
            .where(Order.order_date >= seven_days_ago, Order.business_profile_id == profile_id)
            .group_by(Product.id, Product.code, Product.name)
            .order_by(func.sum(OrderItem.quantity).desc())
            .limit(1)
        )
        top_sku_row = top_sku_result.first()
        if top_sku_row:
            lines.append(
                f"- En çok satan SKU: {top_sku_row.code} ({top_sku_row.name}) — {top_sku_row.qty} adet"
            )

    # ------------------------------------------------------------------
    # 3. Yorum özeti — all reviews (not last-7-days; seed only has 168)
    # ------------------------------------------------------------------
    lines.append("\nYORUM ÖZETİ:")

    review_agg_result = await db.execute(
        select(func.count(), func.avg(Review.rating)).select_from(Review).where(
            Review.business_profile_id == profile_id
        )
    )
    review_agg = review_agg_result.one()
    total_reviews = review_agg[0] or 0
    avg_rating = review_agg[1]

    if total_reviews == 0:
        lines.append("- Yorum kaydı yok.")
    else:
        avg_str = f"{avg_rating:.1f}" if avg_rating is not None else "—"
        lines.append(f"- Toplam yorum: {total_reviews}, ortalama puan: {avg_str}/5")

        # Sentiment distribution — Turkish literals per memory turkish-statuses-as-strings
        sent_result = await db.execute(
            select(Review.sentiment, func.count().label("cnt"))
            .where(Review.business_profile_id == profile_id)
            .group_by(Review.sentiment)
        )
        sent_rows = sent_result.all()
        sent_map: dict[str, int] = {row.sentiment: row.cnt for row in sent_rows}
        pozitif = sent_map.get("pozitif", 0)
        negatif = sent_map.get("negatif", 0)
        notr = sent_map.get("nötr", 0)
        # Percentages that sum to 100 (remainder goes to nötr to avoid rounding drift)
        if total_reviews > 0:
            pct_poz = round(pozitif / total_reviews * 100)
            pct_neg = round(negatif / total_reviews * 100)
        else:
            pct_poz = pct_neg = 0
        lines.append(
            f"- Duygu dağılımı: %{pct_poz} pozitif, %{pct_neg} negatif, %{100 - pct_poz - pct_neg} nötr"
        )

    # ------------------------------------------------------------------
    # 4. İade özeti — all returns
    # ------------------------------------------------------------------
    lines.append("\nİADE ÖZETİ:")

    return_count_result = await db.execute(
        select(func.count()).select_from(ReturnItem).where(ReturnItem.business_profile_id == profile_id)
    )
    total_returns = return_count_result.scalar_one()

    if total_returns == 0:
        lines.append("- İade kaydı yok.")
    else:
        lines.append(f"- Toplam iade: {total_returns}")

        top_reason_result = await db.execute(
            select(ReturnItem.reason_code, func.count().label("cnt"))
            .where(ReturnItem.business_profile_id == profile_id)
            .group_by(ReturnItem.reason_code)
            .order_by(func.count().desc())
            .limit(1)
        )
        top_reason_row = top_reason_result.first()
        if top_reason_row:
            lines.append(
                f"- En sık iade nedeni: {top_reason_row.reason_code} ({top_reason_row.cnt} adet)"
            )

    # ------------------------------------------------------------------
    # 5. Tarih bilgisi
    # ------------------------------------------------------------------
    lines.append(f"\nBağlam oluşturulma zamanı: {now_utc.isoformat()}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


async def build_business_context(db: AsyncSession, profile_id: int = 1) -> BusinessContext:
    """Return a ``BusinessContext`` with the Turkish bullet-block and its cache key.

    Checks the in-process LRU cache first. On miss, queries the DB and caches
    the result. Cache entries are invalidated automatically when max IDs or the
    UTC date changes.
    """
    now_utc = datetime.now(UTC)
    date_utc = now_utc.date().isoformat()

    cache_key = await _compute_cache_key(db, date_utc, profile_id)

    if cache_key in _cache:
        _cache.move_to_end(cache_key)  # refresh LRU position
        log.debug("business_context.cache_hit", cache_key=cache_key[:8])
        return _cache[cache_key]

    log.debug("business_context.cache_miss", cache_key=cache_key[:8])
    text = await _assemble_text(db, now_utc, profile_id)
    ctx = BusinessContext(text=text, cache_key=cache_key)

    _cache[cache_key] = ctx
    _cache.move_to_end(cache_key)

    # Evict oldest entry if over the size cap
    while len(_cache) > _CACHE_MAX:
        _cache.popitem(last=False)

    return ctx
