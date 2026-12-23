"""FastAPI entry point for the Task 01 foundation."""

from __future__ import annotations

import structlog
from fastapi import FastAPI

from app.api.routes import build_router
from app.config.settings import Settings
from app.observability.logging import configure_logging

APP_VERSION = "0.1.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create an application without contacting external services or opening databases."""
    active_settings = settings or Settings()
    configure_logging(active_settings.log_level)
    logger = structlog.get_logger(__name__)

    application = FastAPI(
        title="Incident Intelligence",
        description="Read-only evidence-driven incident investigation foundation.",
        version=APP_VERSION,
        docs_url="/docs" if active_settings.app_environment != "production" else None,
    )
    application.state.settings = active_settings
    application.include_router(build_router(APP_VERSION))
    logger.info("application_configured", version=APP_VERSION)
    return application


app = create_app()
