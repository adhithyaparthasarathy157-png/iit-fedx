"""One local controller per investigation. A committed pending read is never replayed."""

import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

import structlog

from app.assessment.engine import assess
from app.config import Settings
from app.evidence.store import SQLiteStore
from app.hypotheses.plan import InvestigationPlan
from app.hypotheses.planner import build_plan
from app.schemas.enums import ToolExecutionStatus as Status
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry
from app.workflow.execution import Checkpoint, Limits, Step
from app.workflow.state import InvestigationState


def _digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def _history(calls):
    return _digest([c.model_dump(mode="json") for c in calls])


def _next(cp, **updates):
    return Checkpoint.model_validate({**cp.model_dump(), "sequence": cp.sequence + 1, **updates})


def _validate(state, store, gateway, p):
    if (
        p.investigation_id != state.investigation_id
        or store.get_plan(state.investigation_id, p.plan_id) != p
    ):
        raise ValueError("unknown or altered investigation plan")
    fresh = build_plan(state, store, gateway, p.policy, p.assessment, limit=p.capacity)
    # Random request IDs and creation times do not affect selection.
    exclude = {
        "created_at": True,
        "plan_id": True,
        "candidates": {"__all__": {"created_at"}},
        "actions": {"__all__": {"request": {"request_id"}}},
    }
    if fresh.capacity and fresh.model_dump(exclude=exclude) != p.model_dump(exclude=exclude):
        raise ValueError("stale or conflicting plan")


def _stop(cp, p, state, gateway):
    if p.assessment.incident_status == "false_alarm":
        return "false_alarm"
    if datetime.now(UTC) >= cp.deadline or not gateway._seconds():
        return "deadline_exceeded"
    if (
        state.usage.iterations >= min(cp.limits.iterations, gateway.iteration_limit)
        or state.usage.tool_calls >= cp.limits.total_calls
        or not gateway._remaining
        or len(state.tool_calls) >= 256
        or len(state.evidence_references) >= cp.limits.records
        or sum(len(c.retrieved_evidence) for c in state.tool_calls) >= 4096
        or not cp.limits.action_cost
        or not p.capacity
    ):
        return "budget_exhausted"
    if "insufficient_evidence" in p.stops:
        return "insufficient_evidence"
    if "no_supported_candidate" in p.stops:
        return "no_supported_candidate"
    if not p.actions:
        if "sources_unavailable" in p.stops:
            return "sources_unavailable"
        if "low_value" in p.stops:
            return "no_eligible_actions"
        return "human_input"
    if any(h.contradictory_evidence_ids for h in p.candidates) and "indistinguishable" in p.stops:
        return "human_input"
    return None


def _finish(store, cp, reason):
    outcome = "completed" if reason == "false_alarm" else "uncertain"
    final = _next(cp, outcome=outcome, reason=reason)
    store._advance(cp, final)
    return final


def _incorporate(cp, p, state, store, gateway):
    call = state.tool_calls[-1]
    request = p.actions[0].request
    if (
        len(state.tool_calls) != cp.call_count + 1
        or call.request_id != cp.pending
        or request.request_id != cp.pending
        or call.operation != request.operation
        or call.tool_name != request.tool_id
        or call.investigation_id != cp.investigation_id
        or (call.execution_status != Status.DENIED and call.resource_id != p.resource)
    ):
        raise ValueError("call does not match pending action")
    updated = build_plan(state, store, gateway, p.policy)
    changed = (
        p.assessment.domains != updated.assessment.domains
        or p.assessment.incident_status != updated.assessment.incident_status
        or [(h.hypothesis_id, h.contextual_ids) for h in p.candidates]
        != [(h.hypothesis_id, h.contextual_ids) for h in updated.candidates]
    )
    step = Step(
        from_plan=p.plan_id,
        request_id=call.request_id,
        call_id=call.tool_call_id,
        tool=call.tool_name,
        status=call.execution_status,
        evidence=[r.evidence_id for r in call.retrieved_evidence],
        changed=changed,
        to_plan=updated.plan_id,
    )
    reason = None
    match call.execution_status:
        case Status.DENIED:
            reason = "authorization_rejected"
        case Status.BUDGET_EXHAUSTED:
            reason = "deadline_exceeded" if not gateway._seconds() else "budget_exhausted"
        case Status.TIMEOUT:
            reason = "timeout" if gateway._seconds() else "deadline_exceeded"
        case Status.FAILED:
            reason = {
                "source_unavailable": "sources_unavailable",
                "invalid_output": "invalid_response",
                "invalid_dataset": "invalid_response",
            }.get(call.sanitized_error, "execution_failure")
        case Status.PARTIAL:
            reason = "invalid_response" if call.invalid_records else "human_input"
        case Status.SUCCESS:
            if not gateway._seconds() or datetime.now(UTC) >= cp.deadline:
                reason = "deadline_exceeded"
            elif not changed and not (
                updated.actions
                and (
                    updated.actions[0].value == "distinguish"
                    or updated.actions[0].request.operation
                    in {"pipelines", "quality", "cloud", "schema"}
                )
                and (not cp.steps or cp.steps[-1].changed)
            ):
                reason = "low_value"
        case _:
            reason = "execution_failure"
    outcome = "running"
    if reason:
        outcome = (
            "interrupted"
            if reason
            in {"authorization_rejected", "execution_failure", "timeout", "invalid_response"}
            else "uncertain"
        )
    after = _next(
        cp,
        plan_id=updated.plan_id,
        plan_digest=_digest(updated.model_dump(mode="json")),
        call_count=len(state.tool_calls),
        history_digest=_history(state.tool_calls),
        usage=state.usage.model_copy(),
        pending=None,
        steps=(*cp.steps, step),
        outcome=outcome,
        reason=reason,
    )
    store._advance(cp, after, updated)
    return after, updated


def _drive(cp, p, state, store, gateway):
    while cp.outcome == "running":
        stop = _stop(cp, p, state, gateway)
        if stop:
            return _finish(store, cp, stop)
        action = p.actions[0]
        r = action.request
        if action.estimated_calls > cp.limits.action_cost or any(
            c.request_id == r.request_id
            or (c.tool_name == r.tool_id and c.resource_id == r.resource)
            for c in state.tool_calls
        ):
            return _finish(store, cp, "low_value")
        # Preserve the planner's exact selectors and tighten only its page size.
        size = min(
            cp.limits.records - len(state.evidence_references),
            4096 - sum(len(c.retrieved_evidence) for c in state.tool_calls),
            100,
        )
        request = r.model_copy(update={"parameters": {**r.parameters, "limit": size}})
        usage = state.usage.model_copy(update={"iterations": state.usage.iterations + 1})
        pending = _next(
            cp, pending=r.request_id, usage=usage, outcome="interrupted", reason="outcome_unknown"
        )
        store._advance(cp, pending)
        state.usage = usage.model_copy()
        result = gateway.execute(request)
        if (
            len(state.tool_calls) != pending.call_count + 1
            or result.tool_call_id != state.tool_calls[-1].tool_call_id
            or result.status != state.tool_calls[-1].execution_status
            or result.evidence != state.tool_calls[-1].retrieved_evidence
        ):
            raise ValueError("invalid execution outcome")
        cp, p = _incorporate(pending, p, state, store, gateway)
    return cp


def investigate(
    state: InvestigationState,
    store: SQLiteStore,
    gateway: Gateway,
    initial: InvestigationPlan,
    limits: Limits | None = None,
) -> Checkpoint:
    """Take ownership of a quiescent investigation. Fail closed on inconsistent input."""
    with gateway._control():
        limits = Limits.model_validate(limits.model_dump()) if limits else Limits()
        if state.termination_reason:
            raise ValueError("closed investigation state")
        initial = initial.model_copy(deep=True)
        _validate(state, store, gateway, initial)
        effective = limits.model_copy(
            update={
                "iterations": min(limits.iterations, gateway.iteration_limit),
                "total_calls": min(limits.total_calls, state.usage.tool_calls + gateway._remaining),
            }
        )
        seconds = min(limits.seconds, gateway._seconds())
        cp = Checkpoint(
            investigation_id=state.investigation_id,
            sequence=0,
            plan_id=initial.plan_id,
            plan_digest=_digest(initial.model_dump(mode="json")),
            signal_digest=_digest(state.original_signal.model_dump(mode="json")),
            scope_digest=_digest(gateway.scope_description()),
            incomplete=bool(state.missing_evidence or state.investigation_errors),
            history_digest=_history(state.tool_calls),
            call_count=len(state.tool_calls),
            budget=state.budget.model_copy(),
            usage=state.usage.model_copy(),
            limits=effective,
            deadline=datetime.now(UTC) + timedelta(seconds=seconds),
        )
        store._advance(None, cp)
        gateway._constrain(
            (cp.deadline - datetime.now(UTC)).total_seconds(),
            effective.total_calls - state.usage.tool_calls,
        )
        return _drive(cp, initial, state, store, gateway)


def resume(
    store: SQLiteStore,
    investigation_id: UUID,
    signal: AbnormalSignal,
    registry: Registry,
    resources: frozenset[str],
    settings: Settings,
) -> Checkpoint:
    """Trusted bootstrap supplies the original signal and current authorized registry."""
    cp = store.checkpoint(investigation_id)
    if cp is None or _digest(signal.model_dump(mode="json")) != cp.signal_digest:
        raise ValueError("unknown recovery context")
    p = store.get_plan(investigation_id, cp.plan_id)
    calls = store.history(investigation_id, limit=257)
    if (
        not p
        or _digest(p.model_dump(mode="json")) != cp.plan_digest
        or _history(calls[: cp.call_count]) != cp.history_digest
        or len(calls) not in {cp.call_count, cp.call_count + int(cp.pending is not None)}
    ):
        raise ValueError("conflicting recovery history")
    usage = cp.usage.model_copy()
    if len(calls) > cp.call_count:
        usage.tool_calls += calls[-1].budget_consumed
    refs = {r.evidence_id: r for c in calls for r in c.retrieved_evidence}
    state = InvestigationState(
        investigation_id=investigation_id,
        original_signal=signal,
        budget=cp.budget,
        usage=usage,
        tool_calls=calls,
        evidence_references=list(refs.values()),
        missing_evidence=["Initial collection incomplete"] if cp.incomplete else [],
    )
    gateway = Gateway._restore(state, registry, store, resources, settings)
    if _digest(gateway.scope_description()) != cp.scope_digest:
        raise ValueError("changed authorization scope")
    completed = calls[cp.call_count - len(cp.steps) : cp.call_count]
    for step, call in zip(cp.steps, completed, strict=True):
        if (
            step.call_id != call.tool_call_id
            or step.request_id != call.request_id
            or step.tool != call.tool_name
            or step.status != call.execution_status
            or step.evidence != tuple(r.evidence_id for r in call.retrieved_evidence)
        ):
            raise ValueError("inconsistent step history")
    if cp.pending and (not p.actions or cp.pending != p.actions[0].request.request_id):
        raise ValueError("inconsistent pending action")
    with gateway._control():
        gateway._constrain(
            (cp.deadline - datetime.now(UTC)).total_seconds(),
            cp.limits.total_calls - usage.tool_calls,
        )
        structlog.get_logger(__name__).info(
            "investigation_recovery",
            investigation=str(investigation_id),
            sequence=cp.sequence,
            attempted=cp.pending is not None,
            reconcile=len(calls) > cp.call_count,
            outcome=cp.outcome,
            tool_calls=usage.tool_calls,
            evidence=len(refs),
        )
        if len(calls) > cp.call_count:
            cp, p = _incorporate(cp, p, state, store, gateway)
        elif assess(state, store, p.policy) != p.assessment:
            raise ValueError("invalid recovery assessment")
        return _drive(cp, p, state, store, gateway)
