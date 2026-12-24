"""Bounded first observations selected only from a signal and trusted catalog."""

from datetime import timedelta

from app.assessment.models import Policy
from app.evidence.store import EvidenceRepository
from app.schemas.enums import ToolExecutionStatus
from app.tools.gateway import Gateway
from app.workflow.state import InvestigationState

_ORDER = (
    "logs",
    "metrics",
    "pipelines",
    "quality",
    "schema",
    "cloud",
    "dependencies",
    "configuration",
    "repository",
    "incidents",
)


def discover_initial(
    state: InvestigationState,
    store: EvidenceRepository,
    gateway: Gateway,
    policy: Policy,
    *,
    max_reads: int = 5,
    max_records: int = 256,
) -> list[str]:
    """Retrieve a small general baseline; no expected labels or read sequence enter here."""
    if state.tool_calls or state.evidence_references or state.termination_reason:
        raise ValueError("initial discovery requires a fresh investigation")
    if type(max_reads) is not int or not 1 <= max_reads <= 10:
        raise ValueError("invalid initial read limit")
    if type(max_records) is not int or not 1 <= max_records <= 256:
        raise ValueError("invalid discovery record budget")
    start = policy.as_of - timedelta(seconds=policy.window_seconds)
    available, options = gateway.planning_options(
        state,
        store,
        {"start": start.isoformat(), "end": (policy.as_of + timedelta(microseconds=1)).isoformat()},
    )
    rank = {operation: position for position, operation in enumerate(_ORDER)}
    options.sort(key=lambda request: (rank.get(request.operation, len(rank)), request.tool_id))
    selected: list[str] = []
    for request in options[: min(max_reads, available)]:
        remaining = max_records - len(state.evidence_references)
        if remaining <= 0 or not gateway.remaining_seconds:
            break
        request.parameters["limit"] = min(100, remaining)
        result = gateway.execute(request)
        selected.append(request.operation)
        if result.status not in {ToolExecutionStatus.SUCCESS, ToolExecutionStatus.PARTIAL}:
            continue
        if state.usage.tool_calls >= state.budget.max_tool_calls:
            break
    return selected
