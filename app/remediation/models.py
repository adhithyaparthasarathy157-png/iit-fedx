"""Typed, provider-independent contracts for read-only remediation planning."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, computed_field, model_validator

from app.schemas.base import StrictModel
from app.schemas.signal import AbnormalSignal

RiskLevel = Literal["low", "medium", "high", "critical", "unknown"]
Eligibility = Literal[
    "eligible", "withheld", "no_action_required", "monitoring_sufficient", "incomplete"
]
ReviewStatus = Literal[
    "insufficient_evidence",
    "no_action_required",
    "pending_review",
    "approved",
    "rejected",
    "revision_requested",
    "superseded",
]


class RiskItem(StrictModel, frozen=True):
    category: Literal[
        "service_interruption",
        "data_loss",
        "data_corruption",
        "data_duplication",
        "backward_incompatibility",
        "downstream_disruption",
        "security_exposure",
        "excessive_permissions",
        "configuration_conflict",
        "performance_regression",
        "recovery_complexity",
        "other",
    ]
    description: str = Field(min_length=1, max_length=500)
    applicability: str = Field(min_length=1, max_length=500)
    consequence: str = Field(min_length=1, max_length=500)
    severity: RiskLevel
    mitigation: str = Field(min_length=1, max_length=500)
    evidence_ids: tuple[UUID, ...] = Field(default=(), max_length=128)
    assumption: str | None = Field(default=None, max_length=500)


class ImpactAssessment(StrictModel, frozen=True):
    current_confirmed: tuple[str, ...] = Field(default=(), max_length=64)
    expected_benefit: tuple[str, ...] = Field(default=(), max_length=64)
    potential_negative: tuple[str, ...] = Field(default=(), max_length=64)
    directly_affected: tuple[str, ...] = Field(default=(), max_length=64)
    potential_downstream: tuple[str, ...] = Field(default=(), max_length=128)
    requiring_validation: tuple[str, ...] = Field(default=(), max_length=128)
    unknowns: tuple[str, ...] = Field(default=(), max_length=64)


class ValidationPlan(StrictModel, frozen=True):
    before_change: tuple[str, ...] = Field(min_length=1, max_length=64)
    after_change: tuple[str, ...] = Field(min_length=1, max_length=64)
    success_criteria: tuple[str, ...] = Field(min_length=1, max_length=64)
    failure_criteria: tuple[str, ...] = Field(min_length=1, max_length=64)


class RollbackPlan(StrictModel, frozen=True):
    reversibility: Literal["reversible", "conditional", "unknown", "irreversible"]
    prior_state: str = Field(min_length=1, max_length=1000)
    prerequisites: tuple[str, ...] = Field(min_length=1, max_length=64)
    triggers: tuple[str, ...] = Field(min_length=1, max_length=64)
    restoration: tuple[str, ...] = Field(min_length=1, max_length=64)
    verification: tuple[str, ...] = Field(min_length=1, max_length=64)
    residual_risk: str = Field(min_length=1, max_length=1000)
    limitations: tuple[str, ...] = Field(default=(), max_length=64)


class ChangePreview(StrictModel, frozen=True):
    current_state: str = Field(min_length=1, max_length=2000)
    proposed_state: str = Field(min_length=1, max_length=2000)
    reason: str = Field(min_length=1, max_length=1000)
    evidence_ids: tuple[UUID, ...] = Field(default=(), max_length=128)
    conceptual_only: bool = False


class Alternative(StrictModel, frozen=True):
    title: str = Field(min_length=1, max_length=200)
    approach: str = Field(min_length=1, max_length=2000)
    target_resource: str = Field(min_length=1, max_length=500)
    advantages: tuple[str, ...] = Field(default=(), max_length=32)
    disadvantages: tuple[str, ...] = Field(default=(), max_length=32)
    risks: tuple[str, ...] = Field(default=(), max_length=32)
    expected_impact: tuple[str, ...] = Field(default=(), max_length=32)
    reversibility: str = Field(min_length=1, max_length=300)
    preconditions: tuple[str, ...] = Field(default=(), max_length=32)
    evidence_ids: tuple[UUID, ...] = Field(default=(), max_length=128)


class Recommendation(StrictModel, frozen=True):
    title: str = Field(min_length=1, max_length=200)
    objective: str = Field(min_length=1, max_length=1000)
    target_resource: str = Field(min_length=1, max_length=500)
    affected_component: str = Field(min_length=1, max_length=500)
    verified_problem: str = Field(min_length=1, max_length=2000)
    proposed_change: str = Field(min_length=1, max_length=3000)
    technical_justification: str = Field(min_length=1, max_length=2000)
    evidence_ids: tuple[UUID, ...] = Field(min_length=1, max_length=128)
    preconditions: tuple[str, ...] = Field(min_length=1, max_length=64)
    assumptions: tuple[str, ...] = Field(default=(), max_length=64)
    expected_outcome: str = Field(min_length=1, max_length=1000)
    risk_level: RiskLevel
    impact_summary: tuple[str, ...] = Field(min_length=1, max_length=64)
    confidence: Literal["low", "medium", "high"]
    uncertainty: tuple[str, ...] = Field(default=(), max_length=64)
    preview: ChangePreview
    alternatives: tuple[Alternative, ...] = Field(default=(), max_length=16)
    preferred_rationale: str = Field(min_length=1, max_length=2000)


class SafetyCheck(StrictModel, frozen=True):
    name: str = Field(min_length=1, max_length=120)
    passed: bool
    detail: str = Field(min_length=1, max_length=1000)


class RemediationPlan(StrictModel, frozen=True):
    investigation_id: UUID
    investigation_digest: str = Field(min_length=64, max_length=64, pattern="^[a-f0-9]{64}$")
    eligibility: Eligibility
    reason: str = Field(min_length=1, max_length=2000)
    eligibility_evidence: tuple[UUID, ...] = Field(default=(), max_length=128)
    missing_information: tuple[str, ...] = Field(default=(), max_length=128)
    additional_checks: tuple[str, ...] = Field(default=(), max_length=64)
    recommendation: Recommendation | None = None
    risk_level: RiskLevel
    risks: tuple[RiskItem, ...] = Field(default=(), max_length=128)
    impact: ImpactAssessment
    validation: ValidationPlan | None = None
    rollback: RollbackPlan | None = None
    safety_checks: tuple[SafetyCheck, ...] = Field(min_length=1, max_length=64)
    approval_eligible: bool
    eligibility_reasons: tuple[str, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def consistent(self):
        if (self.recommendation is None) != (self.eligibility != "eligible"):
            raise ValueError("recommendation and eligibility are inconsistent")
        if self.approval_eligible and (
            self.eligibility != "eligible" or self.validation is None or self.rollback is None
        ):
            raise ValueError("approval eligibility requires a complete recommendation")
        return self

    @computed_field
    @property
    def approval_ready(self) -> bool:
        """Single backend readiness predicate used for package status and decisions."""
        return bool(
            self.approval_eligible
            and self.eligibility == "eligible"
            and self.recommendation is not None
            and self.validation is not None
            and self.rollback is not None
            and all(check.passed for check in self.safety_checks)
            and not self.eligibility_reasons
        )


class ReviewDecision(StrictModel, frozen=True):
    decision_id: UUID
    package_id: UUID
    package_version: int = Field(ge=1)
    action: Literal["approve", "reject", "request_revision"]
    reviewer: str | None = Field(default=None, max_length=200)
    comments: str | None = Field(default=None, max_length=4000)
    decided_at: AwareDatetime
    previous_status: ReviewStatus
    current_status: ReviewStatus

    @model_validator(mode="after")
    def feedback_required(self):
        if self.action in ("reject", "request_revision") and len((self.comments or "").strip()) < 3:
            raise ValueError("meaningful feedback is required for rejection or revision")
        return self


class Level2Event(StrictModel, frozen=True):
    event_id: UUID
    investigation_id: UUID
    package_id: UUID
    package_version: int = Field(ge=1)
    stage: Literal[
        "eligibility_assessed",
        "remediation_proposed",
        "risk_assessed",
        "impact_assessed",
        "validation_planned",
        "rollback_planned",
        "safety_checked",
        "package_generated",
        "awaiting_human_review",
        "human_approved",
        "human_rejected",
        "revision_requested",
    ]
    actor: Literal["nexus", "human"]
    summary: str = Field(min_length=1, max_length=1000)
    occurred_at: AwareDatetime


class ApprovalPackage(StrictModel, frozen=True):
    package_id: UUID
    investigation_id: UUID
    investigation_version: str = Field(min_length=64, max_length=64)
    version: int = Field(ge=1)
    created_at: AwareDatetime
    original_signal: AbnormalSignal
    investigation_outcome: str
    severity: str
    failure_domains: tuple[str, ...] = Field(default=(), max_length=64)
    root_cause: str | None = None
    # Human-facing descriptions are kept separate from stable machine identity.
    causal_chain: tuple[str, ...] = Field(default=(), max_length=128)
    causal_claim_ids: tuple[UUID, ...] = Field(default=(), max_length=128)
    causal_claim_evidence: dict[str, tuple[UUID, ...]] = Field(default_factory=dict)
    evidence_labels: dict[str, str] = Field(default_factory=dict)
    executive_summary: str = Field(default="", max_length=10_000)
    diagnosis_confidence: str
    supporting_evidence: tuple[UUID, ...] = Field(default=(), max_length=512)
    contradictory_evidence: tuple[UUID, ...] = Field(default=(), max_length=512)
    missing_information: tuple[str, ...] = Field(default=(), max_length=128)
    affected_resources: tuple[str, ...] = Field(default=(), max_length=256)
    plan: RemediationPlan
    review_status: ReviewStatus
    decision_history: tuple[ReviewDecision, ...] = Field(default=(), max_length=256)
    investigation_usage: dict[str, object] = Field(default_factory=dict)
    read_only_statement: str = "NEXUS is advisory. No operational changes are applied."
    previous_package_id: UUID | None = None
    material_changes: tuple[str, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def identity_matches(self):
        if self.investigation_id != self.plan.investigation_id:
            raise ValueError("approval package investigation does not match its plan")
        return self
