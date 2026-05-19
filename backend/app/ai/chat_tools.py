"""Groq function-calling tool definitions and Python executors.

Two tools exposed to the chat-v2 endpoint:
  - get_product_performance(product_name)
  - get_cashflow_status()

When the model emits a tool_call, the runtime dispatches via
``execute_tool_call(name, args)`` which returns a JSON string suitable
for the ``role: "tool"`` message payload.
"""

from __future__ import annotations

import json
from typing import Any

import structlog
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product
from app.services.forecast import cashflow_forecast
from app.services.stock_assistant import _compute_velocity_map

log = structlog.get_logger()


# ---------------------------------------------------------------------------
# Tool schemas (Groq function-calling format)
# ---------------------------------------------------------------------------

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_product_performance",
            "description": (
                "Bir ürünün anlık stok, fiyat ve son 30 gün satış hızı bilgisini "
                "veritabanından çeker. İşletme sahibi 'X ürünü nasıl gidiyor?' "
                "veya 'X ürününün stoğu kaç?' gibi spesifik bir ürün sorduğunda kullan."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "product_name": {
                        "type": "string",
                        "description": (
                            "Aranacak ürünün adı veya adının bir parçası "
                            "(ILIKE benzeri eşleşme yapılır)."
                        ),
                    }
                },
                "required": ["product_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cashflow_status",
            "description": (
                "Önümüzdeki 7 günün tahmini nakit akışını döner: başlangıç bakiyesi, "
                "bitiş bakiyesi, varsa ilk tehlike günü. Nakit, kasa ömrü veya "
                "'paramız yetecek mi?' gibi sorularda kullan."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


TOOL_LABEL_TR: dict[str, str] = {
    "get_product_performance": "Ürün performansını çekiyorum",
    "get_cashflow_status": "Nakit akışını kontrol ediyorum",
}


# ---------------------------------------------------------------------------
# Executors
# ---------------------------------------------------------------------------


async def _get_product_performance(
    db: AsyncSession,
    profile_id: int,
    product_name: str,
) -> dict[str, Any]:
    """ILIKE-search products by name; return performance metrics for the match."""
    term = (product_name or "").strip()
    if not term:
        return {"status": "invalid_query", "message": "Boş ürün adı."}

    rows = list(
        (
            await db.execute(
                select(Product)
                .where(
                    Product.business_profile_id == profile_id,
                    Product.name.ilike(f"%{term}%"),
                )
                .order_by(Product.stock_quantity.desc())
                .limit(3)
            )
        )
        .scalars()
        .all()
    )

    if not rows:
        return {"status": "not_found", "query": term}

    if len(rows) > 1:
        return {
            "status": "multiple_matches",
            "query": term,
            "candidates": [
                {"id": int(p.id), "name": p.name, "category": p.category}
                for p in rows
            ],
        }

    product = rows[0]
    velocity_map = await _compute_velocity_map(db, profile_id)
    velocity = float(velocity_map.get(int(product.id), 0.0))
    stock = int(product.stock_quantity)
    days_of_supply = round(stock / velocity, 1) if velocity > 0 else None

    return {
        "status": "ok",
        "product": {
            "id": int(product.id),
            "name": product.name,
            "category": product.category,
            "stock_quantity": stock,
            "price_tl": round(int(product.price_cents) / 100.0, 2),
            "cost_tl": round(int(product.cost_cents or 0) / 100.0, 2),
            "daily_velocity": round(velocity, 2),
            "days_of_supply": days_of_supply,
            "rating_avg": product.rating_avg,
            "rating_count": int(product.rating_count or 0),
            "is_bestseller": bool(product.is_bestseller),
        },
    }


async def _get_cashflow_status(
    db: AsyncSession,
    profile_id: int,
) -> dict[str, Any]:
    """Compact 7-day cash-flow snapshot for the chat tool surface."""
    projection = await cashflow_forecast(db, horizon_days=7, profile_id=profile_id)
    days_until_danger: int | None = None
    if projection.first_danger_date:
        # Resolve relative to today using the Python stdlib only
        import datetime as dt
        from datetime import UTC, datetime

        try:
            today = datetime.now(UTC).date()
            danger_date = dt.date.fromisoformat(projection.first_danger_date)
            days_until_danger = max(0, (danger_date - today).days)
        except ValueError:
            days_until_danger = None

    return {
        "status": "ok",
        "horizon_days": projection.horizon_days,
        "starting_balance_tl": round(projection.starting_balance_cents / 100.0, 2),
        "ending_balance_tl": round(projection.end_balance_cents / 100.0, 2),
        "total_inflow_tl": round(projection.total_in_cents / 100.0, 2),
        "total_outflow_tl": round(projection.total_out_cents / 100.0, 2),
        "first_danger_date": projection.first_danger_date,
        "days_until_danger": days_until_danger,
    }


async def execute_tool_call(
    db: AsyncSession,
    profile_id: int,
    name: str,
    args: dict[str, Any],
) -> str:
    """Dispatch a single tool call and return a JSON string for the LLM."""
    try:
        if name == "get_product_performance":
            result = await _get_product_performance(
                db, profile_id, args.get("product_name", "")
            )
        elif name == "get_cashflow_status":
            result = await _get_cashflow_status(db, profile_id)
        else:
            result = {"status": "unknown_tool", "name": name}
    except Exception as exc:  # noqa: BLE001 — tool errors must not crash the stream
        log.error("chat_tools.execute_failed", name=name, error=str(exc))
        result = {"status": "error", "message": "Veri çekilemedi."}

    return json.dumps(result, ensure_ascii=False)


def short_preview(name: str, raw_json: str, max_len: int = 120) -> str:
    """Build a tiny human-readable preview string for the SSE tool_result frame."""
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError:
        return raw_json[:max_len]

    status = data.get("status")
    if name == "get_product_performance":
        if status == "ok":
            p = data.get("product", {})
            return (
                f"{p.get('name', '?')} — stok {p.get('stock_quantity', '?')}, "
                f"fiyat ₺{p.get('price_tl', '?')}"
            )
        if status == "not_found":
            return f"'{data.get('query', '')}' için eşleşme bulunamadı."
        if status == "multiple_matches":
            n = len(data.get("candidates", []))
            return f"{n} olası eşleşme bulundu."
    if name == "get_cashflow_status" and status == "ok":
        return (
            f"7 günlük bakiye ₺{data.get('starting_balance_tl', '?')}"
            f" → ₺{data.get('ending_balance_tl', '?')}"
        )
    return raw_json[:max_len]
