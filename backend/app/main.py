from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.v1 import health
from app.api.v1 import products, orders, returns, reviews, competitors, dashboard, demo, chat, analytics
from app.config import get_settings
from app.db.init import init_models
from app.observability.logging import configure_logging

log = structlog.get_logger()


async def _turkish_rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Return a Turkish-language 429 body for rate-limited endpoints."""
    if request.url.path.endswith("/demo/reset"):
        return JSONResponse(
            status_code=429,
            content={"detail": "Demo sıfırlama dakikada bir kez yapılabilir."},
        )
    if request.url.path.endswith("/chat"):
        return JSONResponse(
            status_code=429,
            content={
                "detail": (
                    "Strateji odası dakikada en fazla 30 mesaj yanıtlayabilir. "
                    "Biraz bekleyip tekrar deneyin."
                )
            },
        )
    if request.url.path.endswith("/summary"):
        return JSONResponse(
            status_code=429,
            content={"detail": "Özet dakikada en fazla 10 kez yenilenebilir."},
        )
    if request.url.path.endswith("/strategy"):
        return JSONResponse(
            status_code=429,
            content={"detail": "Rakip stratejisi dakikada en fazla 10 kez sorgulanabilir."},
        )
    # Fall back to the default slowapi handler message for all other routes
    return JSONResponse(
        status_code=429,
        content={"detail": str(exc.detail)},
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    configure_logging()
    log.info("app.startup")
    await init_models()
    yield
    log.info("app.shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    limiter = Limiter(key_func=get_remote_address)

    app = FastAPI(
        title="BereketAI v2 API",
        description="Backend for the BereketAI portfolio rebuild.",
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _turkish_rate_limit_handler)  # type: ignore[arg-type]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Health checks
    app.include_router(health.router, prefix="/api/v1")
    app.include_router(health.router)  # also reachable at /healthz

    # Data endpoints
    app.include_router(products.router, prefix="/api/v1")
    app.include_router(orders.router, prefix="/api/v1")
    app.include_router(returns.router, prefix="/api/v1")
    app.include_router(reviews.router, prefix="/api/v1")
    app.include_router(competitors.router, prefix="/api/v1")
    app.include_router(dashboard.router, prefix="/api/v1")
    app.include_router(demo.router, prefix="/api/v1")
    app.include_router(chat.router, prefix="/api/v1")
    app.include_router(analytics.router, prefix="/api/v1")

    return app


app = create_app()
