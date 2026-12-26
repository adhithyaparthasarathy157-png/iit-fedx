"""Small local API surface for health and read-only investigations."""

import json
import re
from collections import OrderedDict
from datetime import UTC, datetime
from hashlib import sha256
from time import monotonic
from typing import Annotated, Literal, get_args
from urllib.error import URLError
from urllib.request import Request as URLRequest
from urllib.request import urlopen
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Query, Request, Response, status
from pydantic import Field

from app.adapters.catalog import Catalog
from app.config import Settings
from app.demo_level1 import run_demo
from app.evidence.models import EvidenceSourceType
from app.evidence.store import SQLiteStore
from app.ingestion import UploadPreview, UploadRequest, normalize_upload, register_uploaded
from app.live_source import LiveLogSource
from app.providers.base import ProviderError
from app.providers.openai_compatible import configured_provider
from app.remediation.approval import build_package, package_markdown
from app.remediation.models import ApprovalPackage, Level2Event, RemediationPlan, ReviewDecision
from app.remediation.planner import plan_remediation
from app.schemas.base import StrictModel
from app.schemas.signal import AbnormalSignal
from app.tools.records import ToolCallRecord
from app.tools.registry import Registry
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
    model_identifier: str | None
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
    source_category: str | None = None
    ingestion: str | None = None
    source_file: str | None = None
    record_reference: str | int | None = None


class TraceView(StrictModel):
    calls: list[ToolCallRecord]
    reasoning_mode: str
    execution: Checkpoint
    decision_summaries: list[str]
    level2_events: list[Level2Event] = Field(default_factory=list)


class UploadedReport(StrictModel):
    report: Report
    ingestion: UploadPreview


class LiveObservation(StrictModel):
    source: str
    resource: str
    timestamp: datetime
    message: str
    severity: str | None = None
    correlation_id: str | None = None


class LiveStatus(StrictModel):
    configured: bool
    status: str
    resource: str | None = None
    recent_observations: int
    rejected_records: int


class ReviewRequest(StrictModel):
    expected_version: int = Field(ge=1)
    action: Literal["approve", "reject", "request_revision"]
    reviewer: str | None = Field(default=None, max_length=200)
    comments: str | None = Field(default=None, max_length=4000)


class ReviewResult(StrictModel):
    package: ApprovalPackage
    message: str


def _package_material_changes(
    previous: ApprovalPackage, candidate: ApprovalPackage
) -> tuple[str, ...]:
    """Describe changes to reviewable content, excluding version and timestamp metadata."""
    old_plan = previous.plan
    new_plan = candidate.plan

    def proposal(plan: RemediationPlan) -> dict[str, object] | None:
        item = plan.recommendation
        if item is None:
            return None
        return {
            "title": item.title,
            "objective": item.objective,
            "target": item.target_resource,
            "component": item.affected_component,
            "verified_problem": item.verified_problem,
            "proposed_change": item.proposed_change,
            "technical_justification": item.technical_justification,
            "expected_outcome": item.expected_outcome,
            "confidence": item.confidence,
            "preconditions": item.preconditions,
            "assumptions": item.assumptions,
            "uncertainty": item.uncertainty,
            "change_preview": {
                "current_state": item.preview.current_state,
                "proposed_state": item.preview.proposed_state,
                "reason": item.preview.reason,
            },
            "alternatives": tuple(
                {
                    "title": alternative.title,
                    "approach": alternative.approach,
                    "target": alternative.target_resource,
                    "advantages": alternative.advantages,
                    "disadvantages": alternative.disadvantages,
                    "risks": alternative.risks,
                    "reversibility": alternative.reversibility,
                    "preconditions": alternative.preconditions,
                }
                for alternative in item.alternatives
            ),
        }

    def risk(plan: RemediationPlan) -> dict[str, object]:
        return {
            "level": plan.risk_level,
            "risks": tuple(
                (item.category, item.severity, item.description, item.mitigation)
                for item in plan.risks
            ),
        }

    def impact(plan: RemediationPlan) -> dict[str, object]:
        return plan.impact.model_dump(mode="json")

    def refs(package: ApprovalPackage) -> tuple[str, ...]:
        return tuple(
            package.evidence_labels.get(str(item), "Evidence reference")
            for item in (*package.supporting_evidence, *package.contradictory_evidence)
        )

    comparisons = (
        ("Incident outcome", previous.investigation_outcome, candidate.investigation_outcome),
        ("Incident severity", previous.severity, candidate.severity),
        ("Failure domains", previous.failure_domains, candidate.failure_domains),
        ("Verified root cause", previous.root_cause, candidate.root_cause),
        ("Verified causal chain", previous.causal_chain, candidate.causal_chain),
        ("Recommendation", proposal(old_plan), proposal(new_plan)),
        ("Risk assessment", risk(old_plan), risk(new_plan)),
        ("Impact assessment", impact(old_plan), impact(new_plan)),
        (
            "Validation plan",
            old_plan.validation.model_dump(mode="json") if old_plan.validation else None,
            new_plan.validation.model_dump(mode="json") if new_plan.validation else None,
        ),
        (
            "Rollback plan",
            old_plan.rollback.model_dump(mode="json") if old_plan.rollback else None,
            new_plan.rollback.model_dump(mode="json") if new_plan.rollback else None,
        ),
        ("Supporting evidence", refs(previous), refs(candidate)),
        ("Affected resources", previous.affected_resources, candidate.affected_resources),
        ("Missing information", previous.missing_information, candidate.missing_information),
    )
    return tuple(
        f"{name} changed from {json.dumps(old, ensure_ascii=False, default=str)} to "
        f"{json.dumps(new, ensure_ascii=False, default=str)}."
        for name, old, new in comparisons
        if old != new
    )


def build_router(version: str, investigations) -> APIRouter:
    router = APIRouter(tags=["system"])

    @router.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Liveness response containing no configuration, credentials, or environment details."""
        return HealthResponse(status="ok", version=version)

    settings = investigations.settings
    recent_alerts: OrderedDict[str, tuple[float, UUID]] = OrderedDict()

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

    def alert_key(signal: AbnormalSignal, evidence_digest: str | None = None) -> str:
        identity = json.dumps(
            [
                signal.source,
                signal.resource_id,
                signal.timestamp.isoformat(),
                signal.message,
                signal.severity_hint.value if signal.severity_hint else None,
                signal.correlation_id,
                signal.correlation_ids,
                evidence_digest,
            ],
            sort_keys=True,
            separators=(",", ":"),
        )
        return sha256(identity.encode()).hexdigest()

    def duplicate(signal: AbnormalSignal, evidence_digest: str | None = None) -> Report | None:
        now = monotonic()
        for key, (created, _) in list(recent_alerts.items()):
            if now - created > 300:
                recent_alerts.pop(key, None)
        key = alert_key(signal, evidence_digest)
        existing = recent_alerts.get(key)
        if existing:
            report = investigations.get(existing[1])
            if report is not None:
                recent_alerts.move_to_end(key)
                return report
            recent_alerts.pop(key, None)

        return None

    def remember(
        signal: AbnormalSignal, report: Report, evidence_digest: str | None = None
    ) -> None:
        key = alert_key(signal, evidence_digest)
        recent_alerts[key] = (monotonic(), report.investigation_id)
        while len(recent_alerts) > 512:
            recent_alerts.popitem(last=False)

    def live_source() -> LiveLogSource:
        return LiveLogSource(settings)

    def valid_signal(signal: AbnormalSignal) -> bool:
        return bool(re.fullmatch(r"[\w.-]+", signal.source)) and not re.search(
            r"[\\/;$|^\x60<>]|https?:|(?:^|\s)(?:select|delete|insert|update|drop|alter|exec|"
            r"powershell|cmd|bash|curl|sudo|bearer|password|secret|token|api.key|"
            r"chmod|wget|rm|sh|invoke-expression)\b",
            signal.message,
            re.IGNORECASE,
        )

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
        store = SQLiteStore(settings.database_path)
        usage = store.usage_totals()
        if (
            ready
            and connection == "remote_unchecked"
            and store.provider_response_recorded(settings.model_provider, settings.model_identifier)
        ):
            available = True
            connection = "response_received"
        return Runtime(
            resources=resources,
            demos=list(get_args(Demo)),
            ai_configured=ready,
            catalog_available=bool(resources),
            provider=settings.model_provider if ready else "mock",
            model_identifier=settings.model_identifier if ready else None,
            model_available=available,
            connection_status=connection,
            reasoning_mode=settings.reasoning_mode,
            model_calls=usage["model_calls"],
            reported_tokens=usage["reported_tokens"],
            estimated_tokens=usage["estimated_tokens"],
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
        request: Request,
        signal: AbnormalSignal,
        response: Response,
        mode: Mode = "offline_deterministic",
    ) -> Report:
        if not valid_signal(signal):
            raise HTTPException(status_code=422, detail="Use plain alert text")
        existing = duplicate(signal)
        if existing:
            response.status_code = status.HTTP_200_OK
            return existing
        try:
            report = LocalInvestigationApplication(options(mode, request)).investigate(signal)
            remember(signal, report)
            return report
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Signal or configured source scope is invalid"
            ) from None
        except (OSError, RuntimeError, ProviderError, OverflowError):
            raise HTTPException(
                status_code=503, detail="Configured investigation sources are unavailable"
            ) from None

    @router.post("/investigations/upload/preview", response_model=UploadPreview)
    def preview_upload(request: Request, evidence: UploadRequest) -> UploadPreview:
        options("offline_deterministic", request)
        try:
            return normalize_upload(evidence).summary
        except (ValueError, TypeError, RecursionError, OverflowError):
            raise HTTPException(status_code=422, detail="Evidence could not be validated") from None

    @router.post("/investigations/upload", response_model=UploadedReport, status_code=201)
    def upload_investigation(
        request: Request,
        evidence: UploadRequest,
        response: Response,
        mode: Mode = "offline_deterministic",
    ) -> UploadedReport:
        configuration = options(mode, request)
        if evidence.signal is None:
            raise HTTPException(status_code=422, detail="An abnormal signal is required")
        if not valid_signal(evidence.signal):
            raise HTTPException(status_code=422, detail="Use plain alert text")
        normalized = normalize_upload(evidence)
        if not normalized.summary.usable:
            raise HTTPException(status_code=422, detail="No valid evidence records were found")
        evidence_digest = sha256(
            json.dumps(
                [item.model_dump(mode="json") for item in evidence.files],
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        existing = duplicate(evidence.signal, evidence_digest)
        if existing:
            response.status_code = status.HTTP_200_OK
            return UploadedReport(report=existing, ingestion=normalized.summary)
        try:
            registry = Registry()
            register_uploaded(registry, normalized.records)
            resources = frozenset(
                resource for by_resource in normalized.records.values() for resource in by_resource
            )
            report = LocalInvestigationApplication(configuration).investigate_isolated(
                evidence.signal, registry, resources
            )
            remember(evidence.signal, report, evidence_digest)
            return UploadedReport(report=report, ingestion=normalized.summary)
        except (OSError, RuntimeError, ProviderError, ValueError, OverflowError):
            raise HTTPException(
                status_code=503, detail="Uploaded evidence investigation failed"
            ) from None

    @router.get("/live/status", response_model=LiveStatus)
    def get_live_status() -> LiveStatus:
        source = live_source()
        if not source.configured:
            return LiveStatus(
                configured=False,
                status="not_configured",
                recent_observations=0,
                rejected_records=0,
            )
        records, rejected, connected = source.snapshot()
        if not connected:
            return LiveStatus(
                configured=True,
                status="source_unavailable",
                resource=source.resource,
                recent_observations=0,
                rejected_records=rejected,
            )
        recent = [item for item in records if source.recent(item)]
        return LiveStatus(
            configured=True,
            status="connected" if recent else "no_recent_observations",
            resource=source.resource,
            recent_observations=len(recent),
            rejected_records=rejected,
        )

    @router.get("/live/observations")
    def get_live_observations() -> dict:
        source = live_source()
        records, rejected, connected = source.snapshot()
        recent = [item for item in records if source.recent(item)] if connected else []
        events = []
        for item in recent:
            try:
                content = json.loads(item.content)
            except (ValueError, TypeError):
                continue
            events.append(
                LiveObservation(
                    source="configured-live-log",
                    resource=source.resource,
                    timestamp=item.timestamp,
                    message=content.get("message", ""),
                    severity=content.get("severity") or content.get("status"),
                    correlation_id=(content.get("correlations") or {}).get("event"),
                )
            )
        state = (
            "not_configured"
            if not source.configured
            else "source_unavailable"
            if not connected
            else "connected"
            if events
            else "no_recent_observations"
        )
        return {
            "status": state,
            "resource": source.resource,
            "rejected_records": rejected,
            "observations": events,
        }

    @router.post("/live/investigations", response_model=Report, status_code=201)
    def investigate_live(
        request: Request,
        signal: AbnormalSignal,
        response: Response,
        mode: Mode = "offline_deterministic",
    ) -> Report:
        configuration = options(mode, request)
        if not valid_signal(signal):
            raise HTTPException(status_code=422, detail="Use plain alert text")
        source = live_source()
        if not source.configured or signal.resource_id != source.resource:
            raise HTTPException(
                status_code=422, detail="Signal is outside the configured live source scope"
            )
        existing = duplicate(signal)
        if existing:
            response.status_code = status.HTTP_200_OK
            return existing
        records, _, connected = source.snapshot()
        if not connected or not records:
            raise HTTPException(
                status_code=503, detail="Configured live source is unavailable or empty"
            )
        registry = Registry()
        register_uploaded(registry, {"logs": {source.resource: records}}, prefix="live")
        try:
            report = LocalInvestigationApplication(configuration).investigate_isolated(
                signal, registry, frozenset({source.resource})
            )
            remember(signal, report)
            return report
        except (OSError, RuntimeError, ProviderError, ValueError, OverflowError):
            raise HTTPException(status_code=503, detail="Live investigation failed") from None

    @router.get("/investigations/{investigation_id}", response_model=Report)
    def get_investigation(investigation_id: UUID) -> Report:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return report

    @router.get("/investigations/{investigation_id}/remediation", response_model=RemediationPlan)
    def remediation(investigation_id: UUID) -> RemediationPlan:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        try:
            return plan_remediation(report)
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Remediation could not be grounded in this investigation"
            ) from None

    @router.post(
        "/investigations/{investigation_id}/approval-packages",
        response_model=ApprovalPackage,
        status_code=status.HTTP_201_CREATED,
    )
    def create_approval_package(investigation_id: UUID, response: Response) -> ApprovalPackage:
        report = investigations.get(investigation_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        store = SQLiteStore(settings.database_path)
        packages = store.list_approval_packages(investigation_id)
        if packages:
            response.status_code = status.HTTP_200_OK
            return packages[0]
        try:
            package = build_package(report, plan_remediation(report), version=1)
            store.save_approval_package(package)
            return package
        except ValueError:
            # Concurrent creation is safe: return the persisted winner.
            existing = store.list_approval_packages(investigation_id)
            if existing:
                response.status_code = status.HTTP_200_OK
                return existing[0]
            raise HTTPException(
                status_code=422, detail="Approval package could not be created"
            ) from None

    @router.get("/approval-packages", response_model=list[ApprovalPackage])
    def approval_queue(
        investigation_id: Annotated[UUID | None, Query()] = None,
    ) -> list[ApprovalPackage]:
        return SQLiteStore(settings.database_path).list_approval_packages(investigation_id)

    @router.get("/approval-packages/{package_id}", response_model=ApprovalPackage)
    def get_approval_package(package_id: UUID) -> ApprovalPackage:
        package = SQLiteStore(settings.database_path).get_approval_package(package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Approval package not found")
        return package

    @router.get("/approval-packages/{package_id}/versions", response_model=list[ApprovalPackage])
    def approval_package_versions(package_id: UUID) -> list[ApprovalPackage]:
        store = SQLiteStore(settings.database_path)
        package = store.get_approval_package(package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Approval package not found")
        return sorted(
            store.list_approval_packages(package.investigation_id), key=lambda item: item.version
        )

    @router.post("/approval-packages/{package_id}/review", response_model=ReviewResult)
    def review_approval_package(
        package_id: UUID, body: ReviewRequest, request: Request
    ) -> ReviewResult:
        if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
            raise HTTPException(status_code=403, detail="Cross-origin review rejected")
        store = SQLiteStore(settings.database_path)
        package = store.get_approval_package(package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Approval package not found")
        now = datetime.now(UTC)
        try:
            decision = ReviewDecision(
                decision_id=uuid4(),
                package_id=package_id,
                package_version=body.expected_version,
                action=body.action,
                reviewer=body.reviewer,
                comments=body.comments,
                decided_at=now,
                previous_status=package.review_status,
                current_status={
                    "approve": "approved",
                    "reject": "rejected",
                    "request_revision": "revision_requested",
                }[body.action],
            )
            reviewed = store.review_approval_package(package_id, decision)
        except LookupError:
            raise HTTPException(status_code=404, detail="Approval package not found") from None
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from None
        messages = {
            "approved": "Recommendation approved. No operational changes have been applied.",
            "rejected": "Recommendation rejected. No operational changes have been applied.",
            "revision_requested": ("Revision requested. The previous package has been preserved."),
        }
        if body.action == "request_revision":
            report = investigations.get(reviewed.investigation_id)
            if report is not None:
                try:
                    revised_plan = plan_remediation(report)
                except ValueError:
                    revised_plan = None
                if revised_plan is not None and revised_plan.approval_ready:
                    candidate = build_package(
                        report,
                        revised_plan,
                        version=reviewed.version + 1,
                        previous_package_id=reviewed.package_id,
                    )
                    changes = _package_material_changes(reviewed, candidate)
                    if changes:
                        revised = candidate.model_copy(
                            update={
                                "material_changes": changes,
                                "decision_history": reviewed.decision_history,
                            }
                        )
                        try:
                            store.save_approval_package(revised)
                            reviewed = revised
                        except ValueError:
                            # Another reviewer may have generated the next version first.
                            versions = store.list_approval_packages(reviewed.investigation_id)
                            if versions and versions[0].version > reviewed.version:
                                reviewed = versions[0]
                    else:
                        messages["revision_requested"] += (
                            " No evidence-supported material change was found, so a new package "
                            "version was not created. Obtain additional evidence or run a new "
                            "investigation before preparing a revised proposal."
                        )
                else:
                    gaps = revised_plan.missing_information if revised_plan else ()
                    details = (
                        "; ".join(gaps[:4]) if gaps else "No additional evidence was recorded."
                    )
                    messages["revision_requested"] += (
                        " A new version was not created because the existing investigation does "
                        "not support an approval-ready proposal. Additional evidence or a new "
                        f"investigation is required. {details}"
                    )
            else:
                messages["revision_requested"] += (
                    " A new version was not created because the originating investigation is "
                    "unavailable; restore its evidence or run a new investigation."
                )
        return ReviewResult(
            package=reviewed,
            message=messages["revision_requested"]
            if body.action == "request_revision"
            else messages[reviewed.review_status],
        )

    @router.get("/approval-packages/{package_id}/export")
    def export_approval_package(
        package_id: UUID, format: Literal["json", "markdown"] = Query(default="json")
    ) -> Response:
        package = SQLiteStore(settings.database_path).get_approval_package(package_id)
        if package is None:
            raise HTTPException(status_code=404, detail="Approval package not found")
        if format == "markdown":
            return Response(
                package_markdown(package),
                media_type="text/markdown; charset=utf-8",
                headers={
                    "Content-Disposition": (
                        f'attachment; filename="nexus-approval-v{package.version}.md"'
                    )
                },
            )
        return Response(
            package.model_dump_json(indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="nexus-approval-v{package.version}.json"'
                )
            },
        )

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
                source_category=item.provenance_metadata.get("category"),
                ingestion=item.provenance_metadata.get("ingestion"),
                source_file=item.provenance_metadata.get("filename"),
                record_reference=item.provenance_metadata.get("record_reference"),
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
            level2_events=SQLiteStore(settings.database_path).level2_events(investigation_id),
        )

    @router.get(
        "/investigations/{investigation_id}/level2-events", response_model=list[Level2Event]
    )
    def get_level2_events(investigation_id: UUID) -> list[Level2Event]:
        if investigations.get(investigation_id) is None:
            raise HTTPException(status_code=404, detail="Investigation not found")
        return SQLiteStore(settings.database_path).level2_events(investigation_id)

    return router
