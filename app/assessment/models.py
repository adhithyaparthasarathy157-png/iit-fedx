"""Validated configuration and evidence-linked results for the detection stage."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, FiniteFloat, field_validator, model_validator

from app.hypotheses.models import ConfidenceAssessment
from app.schemas.base import StrictModel, require_aware_utc
from app.schemas.enums import FailureDomain, IncidentStatus, Severity


class MetricRule(StrictModel, frozen=True):
    domain: FailureDomain = FailureDomain.UNKNOWN
    metric: str = Field(min_length=1, max_length=256)
    unit: str = Field(min_length=1, max_length=128)
    upper: FiniteFloat = Field(strict=True)


class Policy(StrictModel, frozen=True):
    as_of: datetime
    window_seconds: int = Field(default=900, strict=True, ge=1, le=86400)
    max_gap_seconds: int = Field(default=120, strict=True, ge=1, le=3600)
    min_span_seconds: int = Field(default=60, strict=True, ge=1, le=3600)
    metrics: tuple[MetricRule, ...] = Field(default=(), max_length=32)
    authoritative_health_sources: tuple[str, ...] = Field(default=(), max_length=32)
    critical_outage_seconds: int = Field(default=600, strict=True, ge=1, le=86400)

    @field_validator("as_of")
    @classmethod
    def utc(cls, value):
        return require_aware_utc(value)

    @model_validator(mode="after")
    def unique_rules(self):
        if len({(m.metric, m.unit) for m in self.metrics}) != len(self.metrics):
            raise ValueError("ambiguous metric policy")
        return self


class Finding(StrictModel, frozen=True):
    evidence_ids: tuple[UUID, ...] = Field(min_length=1, max_length=256)
    symptom: str = Field(min_length=1, max_length=180)
    role: Literal["support", "against", "context"]
    impact: str | None = Field(default=None, max_length=160)


class DomainAssessment(StrictModel, frozen=True):
    domain: FailureDomain
    support: tuple[UUID, ...] = Field(min_length=1, max_length=256)
    against: tuple[UUID, ...] = Field(default=(), max_length=256)
    confidence: Literal["low", "medium"]
    rationale: str = Field(min_length=1, max_length=180)


class Assessment(StrictModel, frozen=True):
    domains: tuple[DomainAssessment, ...] = Field(default=(), max_length=256)
    investigation_id: UUID
    signal_id: UUID
    incident_status: IncidentStatus
    severity: Severity
    severity_rationale: str = Field(
        default="Severity has not been established from available evidence.", max_length=500
    )
    confidence: ConfidenceAssessment
    rationale: str = Field(min_length=1, max_length=300)
    findings: tuple[Finding, ...] = Field(max_length=1024)
    observed_impact: tuple[str, ...]
    potential_impact: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    recommended_collection: tuple[str, ...]
    limitations: tuple[str, ...]

    def references(self, role):
        return tuple(
            dict.fromkeys(i for f in self.findings if f.role == role for i in f.evidence_ids)
        )

    @model_validator(mode="after")
    def consistent(self):
        support = set(self.references("support"))
        against = set(self.references("against"))
        for item in self.domains:
            if (
                item.domain == FailureDomain.UNKNOWN
                or not set(item.support) <= support
                or not set(item.against) <= against
                or set(item.support).intersection(item.against)
            ):
                raise ValueError("unverified domain links")
        if self.incident_status == IncidentStatus.UNKNOWN:
            raise ValueError("assessment requires an outcome")
        if self.incident_status == IncidentStatus.CONFIRMED:
            if (
                not self.references("support")
                or self.severity == Severity.UNKNOWN
                or not self.observed_impact
            ):
                raise ValueError("confirmed assessment requires impact and evidence")
        elif (
            self.incident_status == IncidentStatus.INCONCLUSIVE
            and self.severity != Severity.UNKNOWN
        ):
            raise ValueError("inconclusive investigations cannot assign severity")
        if self.incident_status == IncidentStatus.FALSE_ALARM and not self.references("against"):
            raise ValueError("false alarm requires counterevidence")
        return self

    def state_update(self):
        return {
            "incident_status": self.incident_status,
            "severity": self.severity,
            "failure_domains": sorted({d.domain for d in self.domains}),
        }
