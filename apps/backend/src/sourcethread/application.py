"""Application factory, importable without reading local credentials."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from sourcethread.api.health import router as health_router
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
    application.add_middleware(
        RequestLoggingMiddleware,
        logger=request_logger or create_request_logger(config.log_level),
    )
    application.include_router(health_router)
    return application
