"""Application factory, importable without reading local credentials."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse, Response

from sourcethread.api.accounts import router as account_router
from sourcethread.api.collections import router as collections_router
from sourcethread.api.health import router as health_router
from sourcethread.api.indexes import router as indexes_router
from sourcethread.api.live_questions import router as live_questions_router
from sourcethread.api.memory import router as memory_router
from sourcethread.api.models import router as models_router
from sourcethread.api.questions import router as questions_router
from sourcethread.api.reports import router as reports_router
from sourcethread.api.search import router as search_router
from sourcethread.api.sources import router as sources_router
from sourcethread.core.config import Settings, load_settings
from sourcethread.core.request_logging import RequestLoggingMiddleware, create_request_logger
from sourcethread.db.runtime import Database, Readiness, create_database_engine
from sourcethread.db.schema import expected_revision


def create_app(
    settings: Settings | None = None,
    *,
    request_logger: logging.Logger | None = None,
    readiness_probe: Callable[[], Awaitable[Readiness]] | None = None,
) -> FastAPI:
    config = settings if settings is not None else load_settings()
    revision = expected_revision()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = create_database_engine(config)
        database = Database(engine, revision)
        application.state.database = database
        application.state.readiness_probe = readiness_probe or database.readiness
        try:
            yield
        finally:
            await engine.dispose()

    application = FastAPI(
        title="SourceThread API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/docs" if config.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.app_env != "production" else None,
    )
    application.state.settings = config

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError) -> Response:
        if request.url.path.startswith("/api/v1/me/memory"):
            return JSONResponse({"detail": "Invalid memory settings or note."}, status_code=422)
        if request.url.path.startswith("/api/v1/auth/"):
            # FastAPI's default error includes the rejected input, potentially a password.
            return JSONResponse({"detail": "Invalid account details."}, status_code=422)
        return await request_validation_exception_handler(request, error)

    application.add_middleware(
        RequestLoggingMiddleware,
        logger=request_logger or create_request_logger(config.log_level),
    )
    application.include_router(health_router)
    application.include_router(account_router)
    application.include_router(memory_router)
    application.include_router(collections_router)
    application.include_router(sources_router)
    application.include_router(questions_router)
    application.include_router(reports_router)
    application.include_router(live_questions_router)
    application.include_router(models_router)
    application.include_router(search_router)
    application.include_router(indexes_router)
    return application
