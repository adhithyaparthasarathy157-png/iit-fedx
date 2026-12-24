"""Typed, bounded reasoning context and proposals; none of these grant authority."""

from uuid import UUID

from pydantic import Field

from app.schemas.base import StrictModel
from app.schemas.enums import FailureDomain, HypothesisStatus


class EvidenceBrief(StrictModel, frozen=True):
    evidence_id: UUID
    source: str
    resource: str
    event_time: str | None
    retrieved_at: str
    content: str = Field(max_length=800)
    untrusted: bool = True


class ActionOption(StrictModel, frozen=True):
    action_id: UUID
    tool_id: str
    operation: str
    resource: str
    rationale: str
    related_evidence: tuple[UUID, ...] = ()
    timeline_evidence_ids: tuple[UUID, ...] = ()
    dependency_evidence_ids: tuple[UUID, ...] = ()
    dependency_proximity: int = Field(default=0, ge=0, le=2)


class ReasoningContext(StrictModel, frozen=True):
    schema_version: str = "block-a-v1"
    investigation_id: UUID
    signal: dict[str, object]
    assessment: dict[str, object]
    authorized_resources: tuple[str, ...]
    sources: tuple[dict[str, object], ...]
    evidence: tuple[EvidenceBrief, ...]
    omitted_evidence_ids: tuple[UUID, ...]
    hypotheses: tuple[dict[str, object], ...]
    timeline: tuple[dict[str, object], ...]
    dependency_edges: tuple[dict[str, object], ...]
    prior_actions: tuple[dict[str, object], ...]
    missing_information: tuple[str, ...]
    eligible_actions: tuple[ActionOption, ...]
    remaining_budget: dict[str, int | float]


class HypothesisProposal(StrictModel, frozen=True):
    description: str = Field(min_length=1, max_length=1000)
    failure_domain: FailureDomain = FailureDomain.UNKNOWN
    affected_resource: str
    originating_resource: str | None = None
    supporting_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    contradictory_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    contextual_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    test_sources: tuple[str, ...] = Field(min_length=1, max_length=10)
    testable_predictions: tuple[str, ...] = Field(max_length=8)
    missing_evidence: tuple[str, ...] = Field(max_length=8)
    rationale: str = Field(min_length=1, max_length=1000)


class HypothesisRevision(StrictModel, frozen=True):
    hypothesis_id: UUID
    supporting_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    contradictory_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    contextual_evidence_ids: tuple[UUID, ...] = Field(max_length=32)
    status: HypothesisStatus
    rationale: str = Field(min_length=1, max_length=1000)


class ReasoningResponse(StrictModel, frozen=True):
    proposals: tuple[HypothesisProposal, ...] = Field(max_length=5)
    revisions: tuple[HypothesisRevision, ...] = Field(max_length=16)
    ranked_action_ids: tuple[UUID, ...] = Field(max_length=20)
    decision_summary: str = Field(min_length=1, max_length=1000)
    uncertainty: str = Field(min_length=1, max_length=1000)
    recommend_continue: bool
