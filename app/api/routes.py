"""Minimal non-investigative API routes."""

from fastapi import APIRouter
from pydantic import Field

from app.schemas.base import StrictModel


class HealthResponse(StrictModel):
    status: str = Field(pattern="^ok$")
    version: str = Field(min_length=1)


def build_router(version: str) -> APIRouter:
    router = APIRouter(tags=["system"])

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness response containing no configuration, credentials, or environment details."""
        return HealthResponse(status="ok", version=version)

    return router
