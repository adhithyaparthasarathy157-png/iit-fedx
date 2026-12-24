"""Offline planning contracts. A proposed read carries no authority."""

from typing import Literal
from uuid import UUID, uuid4, uuid5

from pydantic import AwareDatetime, Field, model_validator

from app.assessment.models import Assessment, Policy
from app.hypotheses.models import Hypothesis
from app.schemas.base import StrictModel
from app.tools.registry import ToolRequest


class Candidate(Hypothesis):
    investigation_id: UUID
    signal_id: UUID
    created_at: AwareDatetime
    supporting_evidence_ids: list[UUID] = Field(max_length=256)
    assumptions: tuple[str, ...]
    contextual_ids: tuple[UUID, ...] = ()
    alternatives: tuple[UUID, ...]
    sources: tuple[str, ...]
    priority: Literal["first", "secondary"]
    test_sources: tuple[str, ...]


class Action(StrictModel, frozen=True):
    request: ToolRequest
    tests: tuple[UUID, ...] = Field(min_length=1)
    expected_evidence: str
    expected_outcome: str
    reason: str
    value: Literal["distinguish", "corroborate"]
    estimated_calls: Literal[1] = 1
    prerequisite: str = "Verify snapshot freshness, then use Gateway.execute for scope and budget."
    limitation: str = "An empty or partial page cannot exclude this explanation."

    @property
    def action_id(self) -> UUID:
        return uuid5(
            self.request.investigation_id,
            f"action/{self.request.tool_id}/{self.request.resource}",
        )


Stop = Literal[
    "insufficient_evidence",
    "no_supported_candidate",
    "indistinguishable",
    "sources_unavailable",
    "budget_exhausted",
    "low_value",
    "human_input",
    "false_alarm",
    "reassess_after_read",
]


class InvestigationPlan(StrictModel, frozen=True):
    plan_id: UUID = Field(default_factory=uuid4)
    investigation_id: UUID
    resource: str
    assessment: Assessment
    policy: Policy
    created_at: AwareDatetime
    candidates: tuple[Candidate, ...] = Field(max_length=256)
    context: tuple[UUID, ...] = Field(max_length=256)
    actions: tuple[Action, ...] = Field(max_length=10)
    unavailable: tuple[str, ...]
    capacity: int = Field(strict=True, ge=0, le=10)
    stops: tuple[Stop, ...] = Field(min_length=1)

    def references(self):
        return {e for f in self.assessment.findings for e in f.evidence_ids}

    @model_validator(mode="after")
    def links(self):
        ids = {h.hypothesis_id for h in self.candidates}
        a = self.assessment
        if (
            a.investigation_id != self.investigation_id
            or len(ids) != len(self.candidates)
            or not set(self.context) <= set(a.references("context"))
            or len(self.actions) > self.capacity
        ):
            raise ValueError("invalid plan scope")
        for h in self.candidates:
            if (
                h.investigation_id != self.investigation_id
                or h.signal_id != a.signal_id
                or not set(h.contextual_ids) <= set(self.context)
                or set(h.alternatives) != ids - {h.hypothesis_id}
                or not set(h.supporting_evidence_ids) <= set(a.references("support"))
                or not set(h.contradictory_evidence_ids) <= set(a.references("against"))
            ):
                raise ValueError("invalid candidate links")
        used = set()
        for action in self.actions:
            r = action.request
            if (
                r.investigation_id != self.investigation_id
                or (r.operation, r.resource) in used
                or action.tests
                != tuple(
                    h.hypothesis_id
                    for h in self.candidates
                    if r.operation in h.test_sources
                    and h.affected_resource in {None, r.resource, self.resource}
                    and h.status != "rejected"
                )
                or r.tool_id in self.unavailable
            ):
                raise ValueError("invalid action scope")
            used.add((r.operation, r.resource))
        return self
