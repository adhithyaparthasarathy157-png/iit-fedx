"""Evidence-traceable diagnostic output contracts."""

from __future__ import annotations

from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from app.evidence.models import EvidenceReference
from app.hypotheses.models import ConfidenceAssessment, Hypothesis
from app.schemas.base import StrictModel
from app.schemas.enums import FailureDomain, VerificationStatus


class CausalClaim(StrictModel):
    claim_id: UUID = Field(default_factory=uuid4)
    description: str = Field(min_length=1, max_length=5_000)
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    contradictory_evidence: list[EvidenceReference] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    role: Literal[
        "originating_root_cause",
        "proximate_failure",
        "contributing_condition",
        "downstream_symptom",
        "alternative_explanation",
    ] = "alternative_explanation"
    failure_domain: FailureDomain = FailureDomain.UNKNOWN
    source_resource: str | None = Field(default=None, max_length=512)
    target_resource: str | None = Field(default=None, max_length=512)
    relationship: str | None = Field(default=None, max_length=1_000)
    uncertainty: str | None = Field(default=None, max_length=2_000)

    @model_validator(mode="after")
    def require_evidence_for_verified_claim(self) -> CausalClaim:
        if {r.evidence_id for r in self.supporting_evidence}.intersection(
            r.evidence_id for r in self.contradictory_evidence
        ):
            raise ValueError("conflicting evidence for claim")
        if self.verification_status is VerificationStatus.VERIFIED and not self.supporting_evidence:
            raise ValueError("a verified causal claim requires supporting evidence")
        return self


class RootCauseDiagnosis(StrictModel):
    root_cause_description: str | None = Field(default=None, max_length=5_000)
    proximate_cause: str | None = Field(default=None, max_length=5_000)
    originating_resource: str | None = Field(default=None, max_length=512)
    contributing_conditions: list[str] = Field(default_factory=list, max_length=256)
    unresolved_cause: str | None = Field(default=None, max_length=2_000)
    causal_claims: list[CausalClaim] = Field(default_factory=list)
    causal_chain: list[UUID] = Field(default_factory=list)
    affected_resources: list[str] = Field(default_factory=list)
    supporting_evidence: list[EvidenceReference] = Field(default_factory=list)
    alternative_hypotheses: list[Hypothesis] = Field(default_factory=list)
    confidence: ConfidenceAssessment
    root_cause_confidence: ConfidenceAssessment | None = None
    missing_evidence: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.INCONCLUSIVE

    @model_validator(mode="after")
    def validate_verified_diagnosis(self) -> RootCauseDiagnosis:
        claim_ids = {claim.claim_id for claim in self.causal_claims}
        if len(claim_ids) != len(self.causal_claims):
            raise ValueError("duplicate claim identity")
        if not set(self.causal_chain).issubset(claim_ids):
            raise ValueError("causal_chain must reference declared causal_claims")
        verified_ids = {
            claim.claim_id
            for claim in self.causal_claims
            if claim.verification_status is VerificationStatus.VERIFIED
        }
        if not set(self.causal_chain).issubset(verified_ids):
            raise ValueError("causal_chain may reference only verified claims")
        if self.verification_status is VerificationStatus.VERIFIED:
            if not self.root_cause_description or not any(
                c.role == "originating_root_cause"
                and c.verification_status is VerificationStatus.VERIFIED
                and c.claim_id in self.causal_chain
                for c in self.causal_claims
            ):
                raise ValueError("a verified diagnosis requires a root cause and causal claims")
        return self
