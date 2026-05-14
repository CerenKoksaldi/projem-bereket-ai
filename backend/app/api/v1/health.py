import time
from typing import Literal

import structlog
from fastapi import APIRouter
from groq import AsyncGroq
from pydantic import BaseModel
from sqlalchemy import text

from app.config import get_settings
from app.db.session import DbSession

router = APIRouter(tags=["health"])
log = structlog.get_logger()

_groq_cache: dict[str, tuple[float, Literal["ok", "error"]]] = {}
_GROQ_CHECK_TTL_SECONDS = 60.0


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    db: Literal["ok", "error"]
    groq: Literal["ok", "error", "skipped"]


async def _check_db(db: DbSession) -> Literal["ok", "error"]:
    try:
        await db.execute(text("SELECT 1"))
        return "ok"
    except Exception as exc:
        log.warning("healthz.db_error", error=str(exc))
        return "error"


async def _check_groq() -> Literal["ok", "error", "skipped"]:
    settings = get_settings()
    if not settings.groq_api_key:
        return "skipped"

    cached = _groq_cache.get("status")
    if cached and time.monotonic() - cached[0] < _GROQ_CHECK_TTL_SECONDS:
        return cached[1]

    try:
        client = AsyncGroq(api_key=settings.groq_api_key)
        await client.chat.completions.create(
            model=settings.groq_model,
            max_tokens=1,
            messages=[{"role": "user", "content": "ok"}],
        )
        _groq_cache["status"] = (time.monotonic(), "ok")
        return "ok"
    except Exception as exc:
        log.warning("healthz.groq_error", error=str(exc))
        _groq_cache["status"] = (time.monotonic(), "error")
        return "error"


@router.get("/healthz", response_model=HealthResponse)
async def healthz(db: DbSession) -> HealthResponse:
    """Liveness + dependency check. Caches Groq verification for 60s."""
    db_status = await _check_db(db)
    groq_status = await _check_groq()
    overall: Literal["ok", "degraded"] = (
        "ok" if db_status == "ok" and groq_status in ("ok", "skipped") else "degraded"
    )
    return HealthResponse(status=overall, db=db_status, groq=groq_status)
