"""Local Level 1 investigation API."""

from __future__ import annotations

from pathlib import Path

import structlog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import build_router
from app.config.settings import Settings
from app.observability.logging import configure_logging
from app.workflow.application import LocalInvestigationApplication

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
        max_body_size=5 * 1024 * 1024,
    )

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Framework validation details can contain rejected values, including secrets.
        return JSONResponse(status_code=422, content={"detail": "Invalid request fields"})

    application.state.settings = active_settings
    investigations = LocalInvestigationApplication(active_settings)
    application.state.investigations = investigations
    application.include_router(build_router(APP_VERSION, investigations))
    assets = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    if (assets / "index.html").is_file():
        application.mount("/", StaticFiles(directory=assets, html=True), name="console")
    logger.info("application_configured", version=APP_VERSION)
    return application


app = create_app()
