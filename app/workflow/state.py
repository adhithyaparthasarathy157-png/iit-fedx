"""Shared state model designed for explicit, bounded workflow-node updates."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import Field, NonNegativeInt, PositiveInt, field_validator, model_validator

from app.dependencies.models import DependencyEdge, DependencyNode
from app.evidence.models import EvidenceReference
from app.hypotheses.models import Hypothesis
from app.schemas.base import StrictModel
from app.schemas.enums import (
    FailureDomain,
    IncidentStatus,
    Severity,
    TerminationReason,
    WorkflowStage,
)
from app.schemas.signal import AbnormalSignal
from app.security.redaction import redact_text
from app.timeline.models import TimelineEvent
from app.tools.records import ToolCallRecord


class InvestigationBudget(StrictModel):
    max_iterations: PositiveInt = Field(strict=True, default=12, le=100)
    max_tool_calls: PositiveInt = Field(strict=True, default=40, le=1_000)
    max_model_calls: PositiveInt = Field(strict=True, default=12, le=500)
    max_elapsed_seconds: PositiveInt = Field(strict=True, default=900, le=86_400)
    max_token_usage: PositiveInt = Field(strict=True, default=50_000, le=10_000_000)


class UsageCounters(StrictModel):
    iterations: NonNegativeInt = Field(default=0, strict=True)
    tool_calls: NonNegativeInt = Field(default=0, strict=True)
    model_calls: NonNegativeInt = Field(default=0, strict=True)
    token_usage: NonNegativeInt = Field(default=0, strict=True)
    estimated_token_usage: NonNegativeInt = Field(default=0, strict=True)


def validate_links(references, timeline, nodes, edges, hypotheses):
    known = {r.evidence_id for r in references}
    declared = {n.node_id for n in nodes}
    if len(known) != len(references) or len(declared) != len(nodes):
        raise ValueError("duplicate evidence or node identity")
    for edge in edges:
        if not {edge.source_node_id, edge.target_node_id} <= declared:
            raise ValueError("undeclared dependency node")
    for item in [*timeline, *edges]:
        if any(r.evidence_id not in known for r in item.evidence_references):
            raise ValueError("undeclared timeline or dependency evidence")
    for hypothesis in hypotheses:
        ids = hypothesis.supporting_evidence_ids + hypothesis.contradictory_evidence_ids
        if not set(ids) <= known:
            raise ValueError("undeclared hypothesis evidence")
    return known


class InvestigationState(StrictModel):
    """Pydantic state that can be passed between future LangGraph workflow nodes.

    Graph integrations should exchange ``model_dump(mode='json')`` payloads and
    validate them back into this model at every external boundary.
    """

    investigation_id: UUID = Field(default_factory=uuid4)
    original_signal: AbnormalSignal
    incident_status: IncidentStatus = IncidentStatus.UNKNOWN
    severity: Severity = Severity.UNKNOWN
    failure_domains: list[FailureDomain] = Field(default_factory=list)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    active_hypotheses: list[Hypothesis] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    dependency_nodes: list[DependencyNode] = Field(default_factory=list)
    dependency_edges: list[DependencyEdge] = Field(default_factory=list)
    budget: InvestigationBudget = Field(default_factory=InvestigationBudget)
    usage: UsageCounters = Field(default_factory=UsageCounters)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    investigation_errors: list[str] = Field(default_factory=list)
    current_workflow_stage: WorkflowStage = WorkflowStage.RECEIVED
    termination_reason: TerminationReason | None = None

    @field_validator("investigation_errors")
    @classmethod
    def sanitize_errors(cls, errors):
        return [redact_text(error) for error in errors]

    @model_validator(mode="after")
    def validate_history(self):
        known = validate_links(
            self.evidence_references,
            self.timeline,
            self.dependency_nodes,
            self.dependency_edges,
            self.active_hypotheses,
        )
        if len({c.tool_call_id for c in self.tool_calls}) != len(self.tool_calls):
            raise ValueError("duplicate tool call")
        for call in self.tool_calls:
            if call.investigation_id != self.investigation_id or any(
                r.evidence_id not in known for r in call.retrieved_evidence
            ):
                raise ValueError("inconsistent tool history")
        if sum(c.budget_consumed for c in self.tool_calls) > self.usage.tool_calls:
            raise ValueError("missing tool usage")
        if (
            self.usage.tool_calls > self.budget.max_tool_calls
            or self.usage.iterations > self.budget.max_iterations
            or self.usage.token_usage + self.usage.estimated_token_usage
            > self.budget.max_token_usage
            or self.usage.model_calls > self.budget.max_model_calls
        ):
            raise ValueError("usage exceeds budget")
        return self

    def to_graph_state(self) -> dict[str, object]:
        """Return JSON-safe state for a future LangGraph node boundary."""
        return self.model_dump(mode="json")
