"""Hypothesis models that retain supporting and contradictory evidence separately."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.schemas.base import StrictModel
from app.schemas.enums import ConfidenceLevel, FailureDomain, HypothesisStatus


class ConfidenceAssessment(StrictModel):
    """Ordinal confidence with rationale; this is not calibrated probability."""

    level: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    rationale: str = Field(min_length=1, max_length=2_000)
    uncertainty: str | None = Field(default=None, max_length=2_000)


class Hypothesis(StrictModel):
    hypothesis_id: UUID = Field(default_factory=uuid4)
    description: str = Field(min_length=1, max_length=5_000)
    proposed_failure_domain: FailureDomain = FailureDomain.UNKNOWN
    supporting_evidence_ids: list[UUID] = Field(default_factory=list)
    contradictory_evidence_ids: list[UUID] = Field(default_factory=list)
    required_additional_evidence: list[str] = Field(default_factory=list)
    affected_resource: str | None = None
    originating_resource: str | None = None
    test_sources: tuple[str, ...] = ()
    testable_predictions: tuple[str, ...] = ()
    contextual_evidence_ids: tuple[UUID, ...] = ()
    assumptions: tuple[str, ...] = ()
    status: HypothesisStatus = HypothesisStatus.UNTESTED
    confidence: ConfidenceAssessment = Field(
        default_factory=lambda: ConfidenceAssessment(
            rationale="Not yet evaluated against retrieved evidence."
        )
    )

    @model_validator(mode="after")
    def validate_evidence_sets(self) -> Hypothesis:
        supporting = set(self.supporting_evidence_ids)
        contradictory = set(self.contradictory_evidence_ids)
        if len(supporting) != len(self.supporting_evidence_ids):
            raise ValueError("supporting_evidence_ids must not contain duplicates")
        if len(contradictory) != len(self.contradictory_evidence_ids):
            raise ValueError("contradictory_evidence_ids must not contain duplicates")
        if supporting & contradictory:
            raise ValueError("evidence cannot both support and contradict one hypothesis")
        if self.status is HypothesisStatus.SUPPORTED and not supporting:
            raise ValueError("a supported hypothesis requires supporting evidence")
        if self.status is HypothesisStatus.REJECTED and not contradictory:
            raise ValueError("a rejected hypothesis requires contradictory evidence")
        return self
