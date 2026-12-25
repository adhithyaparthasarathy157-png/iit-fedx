"""Bounded first observations selected only from a signal and trusted catalog."""

from datetime import timedelta

from app.assessment.engine import assess
from app.assessment.models import Policy
from app.evidence.store import EvidenceRepository
from app.hypotheses.planner import build_plan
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
    selected: list[str] = []
    while len(selected) < max_reads:
        if not gateway.remaining_seconds or not gateway._remaining:
            break
        parameters = {
            "start": start.isoformat(),
            "end": (policy.as_of + timedelta(microseconds=1)).isoformat(),
        }
        current = build_plan(
            state,
            store,
            gateway,
            policy,
            assess(state, store, policy),
            limit=max_reads - len(selected),
        )
        if current.assessment.incident_status.value == "false_alarm":
            break
        available, options = gateway.planning_options(state, store, parameters)
        if current.actions:
            candidate_rank = {
                candidate.hypothesis_id: position
                for position, candidate in enumerate(current.candidates)
            }
            candidates = {candidate.hypothesis_id: candidate for candidate in current.candidates}
            attempted = {(call.tool_name, call.resource_id) for call in state.tool_calls}
            options = [
                option for option in options if (option.tool_id, option.resource) not in attempted
            ]

            def priority(option, candidate_by_id=candidates, ranks=candidate_rank):
                targets = [
                    candidate
                    for candidate in candidate_by_id.values()
                    if option.operation in candidate.test_sources
                    and candidate.affected_resource
                    in {None, option.resource, state.original_signal.resource_id}
                ]
                best_target = min(
                    (
                        ranks[candidate.hypothesis_id],
                        candidate.test_sources.index(option.operation),
                    )
                    for candidate in targets
                )
                return (
                    *best_target,
                    option.resource != state.original_signal.resource_id,
                    option.resource,
                    option.tool_id,
                )

            targeted = [
                option
                for option in options
                if any(
                    option.operation in candidate.test_sources for candidate in current.candidates
                )
            ]
            request = (
                min(targeted, key=priority)
                if targeted
                else min(
                    current.actions,
                    key=lambda action: (
                        min(candidate_rank[key] for key in action.tests if key in candidate_rank),
                        action.request.resource != state.original_signal.resource_id,
                        action.request.resource,
                        action.request.tool_id,
                    ),
                ).request
            )
        else:
            attempted = {(call.tool_name, call.resource_id) for call in state.tool_calls}
            order = (
                (
                    "logs",
                    "dependencies",
                    "cloud",
                    "metrics",
                    "pipelines",
                    "quality",
                    "schema",
                    "configuration",
                    "repository",
                    "incidents",
                )
                if len(gateway.authorized_resources) > 1
                else _ORDER
            )
            rank = {operation: position for position, operation in enumerate(order)}
            options = [
                option for option in options if (option.tool_id, option.resource) not in attempted
            ]
            options.sort(
                key=lambda option: (
                    rank.get(option.operation, len(rank)),
                    option.resource != state.original_signal.resource_id,
                    option.resource,
                    option.tool_id,
                )
            )
            if not available or not options:
                break
            request = options[0]
        remaining = max_records - len(state.evidence_references)
        if remaining <= 0 or not gateway.remaining_seconds:
            break
        request = request.model_copy(
            update={"parameters": {**request.parameters, "limit": min(100, remaining)}}
        )
        result = gateway.execute(request)
        selected.append(request.operation)
        if result.status not in {ToolExecutionStatus.SUCCESS, ToolExecutionStatus.PARTIAL}:
            continue
        if state.usage.tool_calls >= state.budget.max_tool_calls:
            break
    return selected
