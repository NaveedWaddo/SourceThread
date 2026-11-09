"""Application construction and the Uvicorn entry point."""

import logging

from fastapi import FastAPI

from sourcethread.api.health import router as health_router
from sourcethread.core.config import Settings, load_settings
from sourcethread.core.request_logging import RequestLoggingMiddleware, create_request_logger


def create_app(
    settings: Settings | None = None,
    *,
    request_logger: logging.Logger | None = None,
) -> FastAPI:
    config = settings if settings is not None else load_settings()
    application = FastAPI(
        title="SourceThread API",
        version="0.1.0",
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


app = create_app()
