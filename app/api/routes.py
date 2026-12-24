"""Small local API surface for health and read-only investigations."""

import json
import re
from datetime import datetime
from typing import Literal, get_args
from urllib.error import URLError
from urllib.request import Request as URLRequest
from urllib.request import urlopen
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import Field

from app.adapters.catalog import Catalog
from app.config import Settings
from app.demo_level1 import run_demo
from app.evidence.models import EvidenceSourceType
from app.evidence.store import SQLiteStore
from app.providers.base import ProviderError
from app.providers.openai_compatible import configured_provider
from app.schemas.base import StrictModel
from app.schemas.signal import AbnormalSignal
from app.tools.records import ToolCallRecord
from app.workflow.application import LocalInvestigationApplication
from app.workflow.diagnose import Report
from app.workflow.execution import Checkpoint
from app.workflow.reconstruction import Event

Mode = Literal["offline_deterministic", "simulated_ai", "ai_assisted"]
Demo = Literal[
    "schema",
    "upstream",
    "permission",
    "api",
    "quality",
    "deployment",
    "false-alarm",
    "insufficient",
]


class Runtime(StrictModel):
    resources: list[str]
    demos: list[Demo]
    ai_configured: bool
    catalog_available: bool
    provider: str
    model_available: bool
    connection_status: str
    reasoning_mode: Mode
    model_calls: int
    reported_tokens: int
    estimated_tokens: int


class Summary(StrictModel):
    investigation_id: UUID
    resource: str
    created: datetime
    outcome: str
    severity: str
    domains: list[str]
    duration: int
    mode: Mode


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

    tool_call_id: UUID
    retrieval_tool: str
    tool_version: str
    content_integrity_hash: str


class TraceView(StrictModel):
    calls: list[ToolCallRecord]
    reasoning_mode: str
    execution: Checkpoint
    decision_summaries: list[str]


def build_router(version: str, investigations) -> APIRouter:
    router = APIRouter(tags=["system"])

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness response containing no configuration, credentials, or environment details."""
        return HealthResponse(status="ok", version=version)

    settings = investigations.settings

    def configured():
        try:
            return configured_provider(settings) is not None
        except (ProviderError, ValueError):
            return False

    def options(mode: Mode, request: Request) -> Settings:
        # A remote web page must not trigger local work or a billable provider request.
        if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
            raise HTTPException(status_code=403, detail="Cross-origin investigation rejected")
        if mode == "ai_assisted" and not configured():
            raise HTTPException(status_code=409, detail="AI provider configuration required")
        return settings.model_copy(update={"reasoning_mode": mode})

    @router.get("/runtime")
    def runtime() -> Runtime:
        try:
            catalog = Catalog.load(settings.source_catalog_path)
            resources = sorted({r for source in catalog.sources for r in source.resources})
        except (OSError, ValueError):
            resources = []
        ready = configured()
        available = False
        connection = "unconfigured"
        if ready:
            from urllib.parse import urlsplit

            parsed = urlsplit(settings.model_base_url)
            if parsed.hostname in {"127.0.0.1", "::1", "localhost"}:
                connection = "unavailable"
                try:
                    request = URLRequest(
                        settings.model_base_url.rstrip("/") + "/models",
                        headers={
                            "Authorization": "Bearer " + settings.model_api_key.get_secret_value()
                        },
                    )
                    with urlopen(request, timeout=1.5) as response:
                        payload = response.read(262144)
                    models = json.loads(payload).get("data", [])
                    available = any(item.get("id") == settings.model_identifier for item in models)
                    connection = "connected" if available else "model_unavailable"
                except (URLError, OSError, ValueError, AttributeError):
                    pass
            else:
                connection = "remote_unchecked"
        rows = SQLiteStore(settings.database_path).report_summaries()
        model_calls = reported = estimated = 0
        for row in rows:
            report = investigations.get(row["investigation_id"])
            if report:
                usage = report.execution.usage
                model_calls += usage.model_calls
                reported += usage.token_usage
                estimated += usage.estimated_token_usage
        return Runtime(
            resources=resources,
            demos=list(get_args(Demo)),
            ai_configured=ready,
            catalog_available=bool(resources),
            provider=settings.model_provider if ready else "mock",
            model_available=available,
            connection_status=connection,
            reasoning_mode=settings.reasoning_mode,
            model_calls=model_calls,
            reported_tokens=reported,
            estimated_tokens=estimated,
        )

    @router.get("/investigations")
    def history() -> list[Summary]:
        return [
            Summary.model_validate(item)
            for item in SQLiteStore(settings.database_path).report_summaries()
        ]

    @router.post("/demos/{scenario}", status_code=201)
    def demo(request: Request, scenario: Demo, mode: Mode = "offline_deterministic") -> Report:
        try:
            return run_demo(scenario, options(mode, request), persist=True)
        except (OSError, RuntimeError, ProviderError, ValueError):
            raise HTTPException(status_code=503, detail="Demo investigation unavailable") from None

    @router.post("/investigations", response_model=Report, status_code=status.HTTP_201_CREATED)
    def create_investigation(
        request: Request, signal: AbnormalSignal, mode: Mode = "offline_deterministic"
    ) -> Report:
        if not re.fullmatch(r"[\w.-]+", signal.source) or re.search(
            r"[\\/;$|^\x60<>]|https?:|(?:^|\s)(?:select|delete|insert|update|drop|alter|exec|"
            r"powershell|cmd|bash|curl|sudo|bearer|password|secret|token|api.key|"
            r"chmod|wget|rm|sh|invoke-expression)\b",
            signal.message,
            re.IGNORECASE,
        ):
            raise HTTPException(status_code=422, detail="Use plain alert text")
        try:
            return LocalInvestigationApplication(options(mode, request)).investigate(signal)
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
                tool_call_id=item.tool_call_id,
                retrieval_tool=item.retrieval_tool,
                tool_version=item.tool_version,
                content_integrity_hash=item.content_integrity_hash,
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

    @router.get("/investigations/{investigation_id}/evidence/{evidence_id}")
    def observation(investigation_id: UUID, evidence_id: UUID) -> dict[str, str]:
        store = SQLiteStore(settings.database_path)
        item = (
            store.get(investigation_id, evidence_id) if store.get_report(investigation_id) else None
        )
        if not item:
            raise HTTPException(status_code=404, detail="Evidence not found")
        return {"sanitized_content": item.sanitized_content}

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
            calls=SQLiteStore(settings.database_path).history(investigation_id, limit=256),
            reasoning_mode=report.execution.reasoning_mode,
            execution=report.execution,
            decision_summaries=report.diagnosis.decision_summaries,
        )

    return router
