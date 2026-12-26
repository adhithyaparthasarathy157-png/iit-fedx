"""Durable controller state. Raw signal text and retrieved content stay out of the journal."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from app.hypotheses.models import Hypothesis
from app.schemas.base import StrictModel
from app.schemas.enums import FailureDomain, HypothesisStatus, ToolExecutionStatus
from app.workflow.state import InvestigationBudget, UsageCounters


class Limits(StrictModel, frozen=True):
    iterations: int = Field(default=12, strict=True, ge=0, le=100)
    total_calls: int = Field(default=40, strict=True, ge=0, le=1000)
    action_cost: int = Field(default=1, strict=True, ge=0, le=1)
    seconds: int = Field(default=900, strict=True, ge=0, le=86400)
    records: int = Field(default=256, strict=True, ge=1, le=256)


class Step(StrictModel, frozen=True):
    sequence: int = Field(default=0, ge=0, le=1000)
    from_plan: UUID
    request_id: UUID
    call_id: UUID
    tool: str
    resource: str | None = None
    status: ToolExecutionStatus
    evidence: tuple[UUID, ...]
    changed: bool
    to_plan: UUID
    decision_changed: bool = False
    selection_method: Literal["deterministic", "simulated_ai", "ai_assisted", "fallback"] = (
        "deterministic"
    )
    action_id: UUID | None = None
    selection_summary: str = Field(default="Deterministic planner order.", max_length=1000)
    reasoning_evidence_ids: tuple[UUID, ...] = ()


class HypothesisRevisionTrace(StrictModel, frozen=True):
    hypothesis_id: UUID
    status: HypothesisStatus
    supporting_evidence_ids: tuple[UUID, ...] = ()
    contradictory_evidence_ids: tuple[UUID, ...] = ()
    contextual_evidence_ids: tuple[UUID, ...] = ()


class HypothesisLifecycleRecord(StrictModel, frozen=True):
    event_id: UUID
    plan_id: UUID
    sequence: int = Field(ge=0, le=1000)
    kind: Literal["evaluated", "no_candidate"]
    hypothesis_id: UUID | None = None
    failure_domain: FailureDomain | None = None
    status: HypothesisStatus | None = None
    confidence_level: Literal["insufficient", "unknown", "low", "medium", "high"] | None = None
    supporting_evidence_ids: tuple[UUID, ...] = ()
    contradictory_evidence_ids: tuple[UUID, ...] = ()
    contextual_evidence_ids: tuple[UUID, ...] = ()
    test_sources: tuple[str, ...] = ()
    summary: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def consistent(self):
        if self.kind == "evaluated" and (
            self.hypothesis_id is None
            or self.failure_domain is None
            or self.status is None
            or self.confidence_level is None
        ):
            raise ValueError("evaluated hypothesis lifecycle record is incomplete")
        if self.kind == "no_candidate" and (
            self.hypothesis_id is not None
            or self.failure_domain is not None
            or self.status is not None
            or self.supporting_evidence_ids
            or self.contradictory_evidence_ids
            or self.contextual_evidence_ids
        ):
            raise ValueError("no-candidate lifecycle record contains hypothesis data")
        return self


class ReasoningRecord(StrictModel, frozen=True):
    sequence: int = Field(default=0, ge=0, le=1000)
    request_id: UUID
    from_plan: UUID | None = None
    to_plan: UUID | None = None
    mode: Literal["simulated_ai", "ai_assisted"]
    provider: str = Field(min_length=1, max_length=128)
    model_id: str = Field(min_length=1, max_length=256)
    status: Literal[
        "pending", "succeeded", "failed", "invalid", "refused", "truncated", "outcome_unknown"
    ]
    attempts: int = Field(ge=0, le=4)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    usage_measurement: Literal["provider_reported", "estimated", "unavailable"]
    reserved_tokens: int = Field(ge=0)
    available_action_ids: tuple[UUID, ...] = ()
    selected_action_id: UUID | None = None
    evidence_ids: tuple[UUID, ...] = ()
    hypothesis_ids: tuple[UUID, ...] = ()
    revisions: tuple[HypothesisRevisionTrace, ...] = ()
    omitted_evidence_ids: tuple[UUID, ...] = ()
    summary: str = Field(min_length=1, max_length=1000)
    fallback: bool = False


Reason = Literal[
    "false_alarm",
    "insufficient_evidence",
    "no_supported_candidate",
    "no_eligible_actions",
    "sources_unavailable",
    "budget_exhausted",
    "deadline_exceeded",
    "low_value",
    "human_input",
    "execution_failure",
    "authorization_rejected",
    "timeout",
    "invalid_response",
    "outcome_unknown",
    "provider_failure",
    "invalid_model_response",
    "model_budget_exhausted",
    "context_limit_exceeded",
    "model_outcome_unknown",
]


class Checkpoint(StrictModel, frozen=True):
    investigation_id: UUID
    sequence: int = Field(ge=0, le=1000)
    plan_id: UUID
    plan_digest: str
    signal_digest: str
    scope_digest: str
    history_digest: str
    incomplete: bool
    call_count: int = Field(ge=0, le=256)
    budget: InvestigationBudget
    usage: UsageCounters
    limits: Limits
    deadline: AwareDatetime
    steps: tuple[Step, ...] = Field(default=(), max_length=100)
    pending: UUID | None = None
    model_pending: bool = False
    reasoning_mode: Literal["offline_deterministic", "simulated_ai", "ai_assisted"] = (
        "offline_deterministic"
    )
    reasoning_events: tuple[ReasoningRecord, ...] = Field(default=(), max_length=200)
    hypothesis_events: tuple[HypothesisLifecycleRecord, ...] = Field(default=(), max_length=1000)
    active_hypotheses: tuple[Hypothesis, ...] = Field(default=(), max_length=256)
    outcome: Literal["running", "completed", "uncertain", "interrupted"] = "running"
    reason: Reason | None = None

    @model_validator(mode="after")
    def consistent(self):
        plan_ids = {self.plan_id}
        plan_ids.update(item.from_plan for item in self.steps)
        plan_ids.update(item.to_plan for item in self.steps)
        plan_ids.update(item.from_plan for item in self.reasoning_events if item.from_plan)
        plan_ids.update(item.to_plan for item in self.reasoning_events if item.to_plan)
        transitions = [
            (item.sequence, item.from_plan, item.to_plan) for item in self.steps if item.sequence
        ]
        transitions.extend(
            (item.sequence, item.from_plan, item.to_plan)
            for item in self.reasoning_events
            if item.sequence and item.from_plan and item.to_plan
        )
        transitions.sort(key=lambda item: item[0])
        if (
            len({s.call_id for s in self.steps}) != len(self.steps)
            or len({item.event_id for item in self.hypothesis_events})
            != len(self.hypothesis_events)
            or any(item.plan_id not in plan_ids for item in self.hypothesis_events)
            or any(item.sequence > self.sequence for item in self.hypothesis_events)
            # A stop can accompany a result or follow it in a separate transaction.
            or self.sequence
            < 2 * (len(self.steps) + sum(bool(item.sequence) for item in self.reasoning_events))
            - int(self.model_pending or self.pending is not None)
            or (self.model_pending and self.pending is not None)
            or (
                self.model_pending
                and (
                    self.outcome != "interrupted"
                    or self.reason != "model_outcome_unknown"
                    or not self.reasoning_events
                    or self.reasoning_events[-1].status != "pending"
                )
            )
            or (self.model_pending and self.sequence % 2 == 0)
            or (self.pending and self.sequence % 2 == 0)
            or len(self.steps) + int(self.pending is not None) > self.usage.iterations
            or any(
                left[2] != right[1] or left[0] >= right[0]
                for left, right in zip(transitions, transitions[1:], strict=False)
            )
            or (transitions and transitions[-1][2] != self.plan_id)
            or (not transitions and self.steps and self.steps[-1].to_plan != self.plan_id)
            or (self.outcome == "running") != (self.reason is None)
            # Legacy checkpoints may use "uncertain" for ordinary terminal stops.
            # New checkpoints use outcome for execution lifecycle and reason for the stop.
            or (self.reason == "false_alarm" and self.outcome != "completed")
            or (self.pending is not None and self.reason != "outcome_unknown")
            or (self.reason == "model_outcome_unknown") != self.model_pending
        ):
            raise ValueError("inconsistent execution trace")
        return self
