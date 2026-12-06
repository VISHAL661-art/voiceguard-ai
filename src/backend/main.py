"""FastAPI application entrypoint for VoiceGuard AI."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.backend.api.routes.analytics import (
    analytics_router,
    reviews_router,
    system_router,
)
from src.backend.api.routes.calls import router as calls_router
from src.backend.api.routes.evaluations import router as evaluations_router
from src.backend.api.routes.policies import router as policies_router
from src.backend.core.config import Settings, get_settings
from src.backend.core.exceptions import VoiceGuardError
from src.backend.core.logging import configure_logging
from src.backend.core.security import InMemoryRateLimiter
from src.backend.database.init_db import init_database
from src.backend.database.session import init_engine

logger = logging.getLogger(__name__)


def create_app(
    settings_override: Settings | None = None,
    *,
    run_init_db: bool = True,
) -> FastAPI:
    """Create and configure a FastAPI instance for production or testing."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)
    init_engine(settings.database_url)
    rate_limiter = InMemoryRateLimiter(max_requests_per_minute=settings.rate_limit_per_minute)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if run_init_db:
            init_database(settings)
        logger.info(
            "VoiceGuard AI started",
            extra={
                "extra_fields": {
                    "evaluation_mode": settings.effective_evaluation_mode,
                    "gemini_configured": settings.has_gemini_key,
                }
            },
        )
        yield

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI Voice Agent Safety & Invariant Verification Framework. "
            "Combines deterministic policy rules, Gemini semantic analysis, and strict runtime invariants."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            client_ip = request.client.host if request.client else "unknown"
            if not rate_limiter.allow(client_ip):
                return JSONResponse(
                    status_code=429,
                    content={"error": "RATE_LIMIT_EXCEEDED", "detail": "Too many requests."},
                )
        return await call_next(request)

    @app.exception_handler(VoiceGuardError)
    async def domain_exception_handler(_request: Request, exc: VoiceGuardError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "detail": exc.message},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"error": "REQUEST_VALIDATION_ERROR", "detail": exc.errors()},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_SERVER_ERROR",
                "detail": "An unexpected internal error occurred.",
            },
        )

    app.include_router(calls_router)
    app.include_router(evaluations_router)
    app.include_router(policies_router)
    app.include_router(analytics_router)
    app.include_router(reviews_router)
    app.include_router(system_router)

    return app


app = create_app()
