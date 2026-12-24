"""Small local API surface for health and read-only investigations."""

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import Field

from app.evidence.models import EvidenceSourceType
from app.providers.base import ProviderError
from app.schemas.base import StrictModel
from app.schemas.signal import AbnormalSignal
from app.workflow.diagnose import Report
from app.workflow.execution import Checkpoint
from app.workflow.reconstruction import Event


class HealthResponse(StrictModel):
    status: str = Field(pattern="^ok$")
    version: str = Field(min_length=1)


class EvidenceView(StrictModel):
    evidence_id: UUID
    source_type: EvidenceSourceType
    resource_id: str | None
    event_timestamp: datetime | None
    retrieved_at: datetime
    sanitized_content: str
    content_truncated: bool
    redaction_applied: bool


class TraceView(StrictModel):
    reasoning_mode: str
    execution: Checkpoint
    decision_summaries: list[str]


def build_router(version: str, investigations) -> APIRouter:
    router = APIRouter(tags=["system"])

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness response containing no configuration, credentials, or environment details."""
        return HealthResponse(status="ok", version=version)

    @router.post("/investigations", response_model=Report, status_code=status.HTTP_201_CREATED)
    def create_investigation(signal: AbnormalSignal) -> Report:
        try:
            return investigations.investigate(signal)
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Signal or configured source scope is invalid"
            ) from None
        except (OSError, RuntimeError, ProviderError, OverflowError):
            raise HTTPException(
                status_code=503, detail="Configured investigation sources are unavailable"
            ) from None

    @router.get("/investigations/{investigation_id}", response_model=Report)
    def get_investigation(investigation_id: UUID) -> Report:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return report

    @router.get("/investigations/{investigation_id}/evidence", response_model=list[EvidenceView])
    def get_evidence(
        investigation_id: UUID,
        limit: int = Query(default=100, ge=1, le=256),
        offset: int = Query(default=0, ge=0, le=4096),
    ) -> list[EvidenceView]:
        records = investigations.evidence(investigation_id, limit=limit, offset=offset)
        if records is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return [
            EvidenceView(
                evidence_id=item.evidence_id,
                source_type=item.source_type,
                resource_id=item.resource_id,
                event_timestamp=item.event_timestamp,
                retrieved_at=item.retrieved_at,
                sanitized_content=item.sanitized_content[:2000],
                content_truncated=len(item.sanitized_content) > 2000,
                redaction_applied=item.redaction.applied,
            )
            for item in records
        ]

    @router.get("/investigations/{investigation_id}/timeline")
    def get_timeline(investigation_id: UUID) -> list[Event]:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return report.timeline

    @router.get("/investigations/{investigation_id}/trace", response_model=TraceView)
    def get_trace(investigation_id: UUID) -> TraceView:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return TraceView(
            reasoning_mode=report.execution.reasoning_mode,
            execution=report.execution,
            decision_summaries=report.diagnosis.decision_summaries,
        )

    return router
