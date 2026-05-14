import structlog
from fastapi import APIRouter, Depends, Request
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.session import get_db
from app.schemas.dashboard import DashboardCounts
from app.services.business_context import clear_cache as clear_business_context_cache

log = structlog.get_logger()

_settings = get_settings()
limiter = Limiter(key_func=get_remote_address)

router = APIRouter(prefix="/demo", tags=["demo"])


@router.post(
    "/reset",
    response_model=DashboardCounts,
    summary="Truncate and re-seed all demo data.",
)
@limiter.limit(_settings.demo_reset_rate_limit)
async def demo_reset(
    request: Request,  # required by slowapi for key extraction
    db: AsyncSession = Depends(get_db),
) -> DashboardCounts:
    """Truncate all six tables and re-seed from the CSV files.

    Rate-limited to 1 request per minute per IP (configurable via
    ``DEMO_RESET_RATE_LIMIT`` env var). Returns the post-seed row counts
    in the same shape as ``GET /api/v1/dashboard/counts``.
    """
    from seeds.seeder import reseed  # type: ignore[import-untyped]  # editable-install path

    log.info("demo.reset.start")
    counts = await reseed(db, True)
    clear_business_context_cache()
    log.info("demo.reset.complete", **counts.model_dump())
    return counts
