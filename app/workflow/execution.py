"""Durable controller state. Raw signal text and retrieved content stay out of the journal."""

from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.base import StrictModel
from app.schemas.enums import ToolExecutionStatus
from app.workflow.state import InvestigationBudget, UsageCounters


class Limits(StrictModel, frozen=True):
    iterations: int = Field(default=12, strict=True, ge=0, le=100)
    total_calls: int = Field(default=40, strict=True, ge=0, le=1000)
    action_cost: int = Field(default=1, strict=True, ge=0, le=1)
    seconds: int = Field(default=900, strict=True, ge=0, le=86400)
    records: int = Field(default=256, strict=True, ge=1, le=256)


class Step(StrictModel, frozen=True):
    from_plan: UUID
    request_id: UUID
    call_id: UUID
    tool: str
    status: ToolExecutionStatus
    evidence: tuple[UUID, ...]
    changed: bool
    to_plan: UUID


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
]


class Checkpoint(StrictModel, frozen=True):
    investigation_id: UUID
    sequence: int = Field(ge=0, le=202)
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
    outcome: Literal["running", "completed", "uncertain", "interrupted"] = "running"
    reason: Reason | None = None

    @model_validator(mode="after")
    def consistent(self):
        if (
            len({s.tool for s in self.steps}) != len(self.steps)
            or len({s.call_id for s in self.steps}) != len(self.steps)
            # A stop can accompany a result or follow it in a separate transaction.
            or self.sequence // 2 != len(self.steps)
            or (self.sequence % 2 and self.outcome == "running")
            or (self.pending and self.sequence % 2 == 0)
            or len(self.steps) + int(self.pending is not None) > self.usage.iterations
            or any(
                left.to_plan != right.from_plan
                for left, right in zip(self.steps, self.steps[1:], strict=False)
            )
            or (self.steps and self.steps[-1].to_plan != self.plan_id)
            or (self.outcome == "running") != (self.reason is None)
            or (self.outcome == "completed") != (self.reason == "false_alarm")
            or (self.pending is not None) != (self.reason == "outcome_unknown")
        ):
            raise ValueError("inconsistent execution trace")
        return self
