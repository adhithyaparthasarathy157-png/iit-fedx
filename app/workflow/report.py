"""JSON-serializable final report contract without remediation instructions."""

from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.dependencies.models import DependencyEdge, DependencyNode
from app.evidence.models import EvidenceReference
from app.schemas.base import StrictModel
from app.schemas.enums import FailureDomain, IncidentStatus, Severity, TerminationReason
from app.schemas.signal import AbnormalSignal
from app.timeline.models import TimelineEvent
from app.workflow.diagnosis import RootCauseDiagnosis
from app.workflow.state import UsageCounters, validate_links


class IncidentReport(StrictModel):
    incident_id: UUID = Field(default_factory=uuid4)
    investigation_id: UUID
    original_signal: AbnormalSignal
    incident_status: IncidentStatus
    severity: Severity
    failure_domains: list[FailureDomain] = Field(default_factory=list)
    diagnosis: RootCauseDiagnosis | None = None
    timeline: list[TimelineEvent] = Field(default_factory=list)
    dependency_nodes: list[DependencyNode] = Field(default_factory=list)
    dependency_edges: list[DependencyEdge] = Field(default_factory=list)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    investigation_summary: str = Field(min_length=1, max_length=10_000)
    usage_summary: UsageCounters
    termination_reason: TerminationReason
    completion_status: Literal["complete", "partial", "interrupted", "unknown"] = "unknown"

    @model_validator(mode="after")
    def validate_report(self):
        diagnosis = self.diagnosis
        known = validate_links(
            self.evidence_references,
            self.timeline,
            self.dependency_nodes,
            self.dependency_edges,
            diagnosis.alternative_hypotheses if diagnosis else [],
        )
        if diagnosis:
            refs = list(diagnosis.supporting_evidence)
            for claim in diagnosis.causal_claims:
                refs.extend(claim.supporting_evidence)
                refs.extend(claim.contradictory_evidence)
            if any(r.evidence_id not in known for r in refs):
                raise ValueError("undeclared diagnosis evidence")
        return self
