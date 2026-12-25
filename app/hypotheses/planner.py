"""Generate bounded alternatives and propose reads. No action is dispatched here."""

import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from uuid import uuid5

from app.adapters.models import Edge, History, Log, Schema
from app.assessment.engine import assess_snapshot
from app.assessment.log_failures import classify_log_failure
from app.assessment.models import Assessment, Policy
from app.evidence.store import SQLiteStore
from app.hypotheses.models import ConfidenceAssessment
from app.hypotheses.plan import Action, Candidate, InvestigationPlan
from app.schemas.enums import FailureDomain as Domain
from app.schemas.enums import HypothesisStatus, IncidentStatus, ToolExecutionStatus
from app.tools.gateway import Gateway
from app.tools.registry import OPERATIONS
from app.workflow.state import InvestigationState

# Predictions are tests of mechanisms, never incident-specific conclusions.
MECHANISMS = {
    Domain.AUTHENTICATION: (
        "A credential or identity-token check may have rejected the request.",
        ("configuration", "repository", "logs", "dependencies", "cloud"),
    ),
    Domain.AUTHORIZATION: (
        "An access rule may have blocked the service identity.",
        ("configuration", "logs", "dependencies", "cloud"),
    ),
    Domain.CONFIGURATION: (
        "An invalid setting may have interrupted processing.",
        ("configuration", "logs", "pipelines", "dependencies"),
    ),
    Domain.RATE_LIMIT: (
        "Request volume may have exceeded a service quota.",
        ("metrics", "logs", "configuration", "cloud"),
    ),
    Domain.API_DEPENDENCY: (
        "An unavailable provider may have interrupted a dependent request.",
        ("dependencies", "cloud", "logs"),
    ),
    Domain.APPLICATION_CODE: (
        "A runtime failure may involve a deployed change.",
        ("repository", "configuration", "logs"),
    ),
    Domain.SQL_TRANSFORMATION: (
        "An invalid transformation may have blocked execution.",
        ("schema", "repository", "pipelines", "logs"),
    ),
    Domain.DATA_PIPELINE: (
        "Execution or retry failure may have interrupted processing.",
        ("pipelines", "logs", "dependencies", "configuration"),
    ),
    Domain.DATA_QUALITY: (
        "Invalid input or output may have blocked a quality gate.",
        ("quality", "schema", "logs", "pipelines"),
    ),
    Domain.CLOUD_SERVICE: (
        "Service unavailability may have interrupted requests.",
        ("cloud", "metrics", "logs", "dependencies"),
    ),
    Domain.SCHEMA_CONTRACT: (
        "A changed column contract may have broken a consumer.",
        ("schema", "repository", "logs", "dependencies"),
    ),
}
CHECK = {
    "logs": "Compare request errors, validation errors and execution failures by correlation.",
    "metrics": "Compare degradation and recovery times with the recorded failure window.",
    "pipelines": "Check whether the failed step preceded validation or followed it.",
    "quality": "Check failed expectations and whether the same input passed on retry.",
    "schema": "Compare column contracts before failure and on successful reads.",
    "configuration": "Check for an effective setting change affecting the failed step.",
    "dependencies": "Check whether an affected provider lies on the resource path.",
    "cloud": "Check independent service availability during the failed operation.",
    "repository": "Check whether deployed consumers require the changed contract.",
}


def _candidates(a, points, created, calls, signal_resource):
    rows = {key: (t, row, source) for t, key, row, source in points}
    groups = defaultdict(list)
    for item in a.domains:
        groups[item.domain].append(item)
    context = tuple(
        k for k in a.references("context") if isinstance(rows[k][1], (History, Edge, Schema))
    )
    if a.incident_status == IncidentStatus.FALSE_ALARM:
        return [], context
    # Require an actual contract difference preceding an observed consumer symptom.
    consumer = groups.get(Domain.DATA_QUALITY, []) + groups.get(Domain.DATA_PIPELINE, [])
    change = []
    if consumer and Domain.SCHEMA_CONTRACT not in groups:
        onset = min(rows[k][0] for item in consumer for k in item.support)
        previous = {}
        for t, key, row, _ in points:
            if isinstance(row, Schema) and t < onset:
                table = row.dataset, row.table
                if table in previous:
                    old = previous[table]
                    if rows[old][0] < t and rows[old][1].columns != row.columns:
                        change = [old, key]
                previous[table] = key
        if change:
            groups[Domain.SCHEMA_CONTRACT] = consumer
    ids = {d: uuid5(a.investigation_id, f"{a.signal_id}/{d}") for d in sorted(groups)}
    result = []
    for domain, hid in ids.items():
        items = groups[domain]
        support = sorted({k for item in items for k in item.support})
        against = sorted({k for item in items for k in item.against})
        sources = sorted({rows[k][2] for k in support})
        inferred = bool(change and domain == Domain.SCHEMA_CONTRACT)
        direct = not inferred and any(i.confidence == "medium" for i in items)
        clear = direct and not against
        statement, operations = MECHANISMS.get(
            domain,
            (
                f"A {domain.value.replace('_', ' ')} failure may explain the observed disruption.",
                ("metrics", "logs", "configuration", "cloud"),
            ),
        )
        reason = (
            "Changed columns preceded a consumer symptom. Compatibility remains unknown."
            if inferred
            else "A scoped failure or mapped breach fits this mechanism."
        )
        if against:
            reason += " Successful observations challenge persistence or dispute the failure."
        if not direct:
            reason += " Evidence is indirect, disputed or incomplete."
        reason += (
            " Only one supporting source."
            if len(sources) == 1
            else " Multiple sources agree but their independence is unverified."
        )
        missing = [
            CHECK[op]
            for op in operations
            if not any(
                c.operation == op and c.execution_status == ToolExecutionStatus.SUCCESS
                for c in calls
            )
        ]
        missing.append("Confirm the mechanism independently for the affected operation.")
        if any(isinstance(rows[k][1], Edge) for k in context) and "dependencies" in operations:
            missing.append("Verify actual use of the observed dependency during the failure.")
        result.append(
            Candidate(
                hypothesis_id=hid,
                investigation_id=a.investigation_id,
                signal_id=a.signal_id,
                created_at=created,
                description=statement,
                proposed_failure_domain=domain,
                supporting_evidence_ids=support,
                contradictory_evidence_ids=against,
                contextual_ids=change if inferred else (),
                alternatives=[i for i in ids.values() if i != hid],
                sources=sources,
                test_sources=operations,
                assumptions=(
                    "The observed condition affected the alerted operation.",
                    "Distinct sources may share an underlying event.",
                ),
                required_additional_evidence=[*a.missing_evidence, *missing],
                status="supported" if clear else "inconclusive",
                priority="first" if clear else "secondary",
                confidence=ConfidenceAssessment(
                    level="medium" if clear else "low",
                    rationale=reason,
                    uncertainty="Independent confirmation and causal order needed.",
                ),
                affected_resource=signal_resource,
            )
        )

    if not result:
        unclassified_errors = [
            key
            for key in a.references("support")
            if isinstance(rows[key][1], Log)
            and (rows[key][1].severity or "").casefold() in {"error", "fatal", "critical"}
            and classify_log_failure(rows[key][1].message) is None
        ]
        if unclassified_errors:
            hypothesis_id = uuid5(a.investigation_id, f"{a.signal_id}/{Domain.UNKNOWN}")
            result.append(
                Candidate(
                    hypothesis_id=hypothesis_id,
                    investigation_id=a.investigation_id,
                    signal_id=a.signal_id,
                    created_at=created,
                    description=(
                        "An unclassified operational error may indicate an incident; "
                        "independent telemetry is needed to identify its mechanism."
                    ),
                    proposed_failure_domain=Domain.UNKNOWN,
                    affected_resource=signal_resource,
                    supporting_evidence_ids=sorted(set(unclassified_errors)),
                    contradictory_evidence_ids=[],
                    assumptions=("The recorded error affected the alerted operation.",),
                    contextual_ids=(),
                    alternatives=(),
                    sources=tuple(sorted({rows[key][2] for key in unclassified_errors})),
                    priority="secondary",
                    test_sources=tuple(sorted(OPERATIONS)),
                    required_additional_evidence=(
                        "Retrieve one independent source with the same time or resource context.",
                    ),
                    status=HypothesisStatus.INCONCLUSIVE,
                    confidence=ConfidenceAssessment(
                        level="low",
                        rationale=(
                            "A severe error is recorded, but no supported failure mechanism "
                            "matches its wording."
                        ),
                        uncertainty="Failure domain and causal context remain unknown.",
                    ),
                )
            )

    def rank(h):
        # At equal confidence, an explicit operation error is more specific
        # than the generic scheduler status it may explain.
        explicit = any(isinstance(rows[k][1], Log) for k in h.supporting_evidence_ids)
        return h.priority, not explicit, h.proposed_failure_domain

    return sorted(result, key=rank), context


def _actions(candidates, options, attempted, related_resources, signal_resource, unavailable=()):
    ranked = []
    seen = set()
    for request in sorted(options, key=lambda r: r.tool_id):
        op = request.operation
        key = (request.tool_id, request.resource)
        if key in attempted or request.tool_id in unavailable or (op, request.resource) in seen:
            continue
        if (
            request.resource != signal_resource
            and request.resource not in related_resources
            and request.operation != "dependencies"
        ):
            continue
        targets = [
            h
            for h in candidates
            if op in h.test_sources
            and h.status != "rejected"
            and (
                h.affected_resource is None
                or h.affected_resource == request.resource
                or request.resource == signal_resource
                or request.resource in related_resources
            )
        ]
        if not targets:
            continue
        seen.add((op, request.resource))
        selective = len(targets) < len(candidates)
        disputed = any(h.contradictory_evidence_ids for h in targets)
        reason = (
            "Tests a subset of alternatives against the others."
            if selective
            else "Seek independent confirmation of the observed mechanism."
        )
        if disputed:
            reason += " Reconcile successful and failed observations."
        rank = (not selective, not disputed, -len(targets), op)
        ranked.append(
            (
                rank,
                Action(
                    request=request,
                    tests=[h.hypothesis_id for h in targets],
                    expected_evidence=CHECK[op],
                    expected_outcome=(
                        "A matching failure favors "
                        + ", ".join(h.proposed_failure_domain for h in targets)
                        + ". A successful check in the same episode challenges persistence."
                    ),
                    reason=reason,
                    value="distinguish" if selective else "corroborate",
                ),
            )
        )
    return [action for _, action in sorted(ranked, key=lambda item: item[0])]


def _observed_related_resources(state, store, gateway, policy):
    related = set()
    for call in state.tool_calls:
        if call.operation != "dependencies" or call.execution_status != ToolExecutionStatus.SUCCESS:
            continue
        for reference in call.retrieved_evidence:
            fact = store.get(state.investigation_id, reference.evidence_id)
            if (
                not fact
                or fact.tool_call_id != call.tool_call_id
                or fact.resource_id not in gateway.authorized_resources
                or not fact.event_timestamp
                or not 0
                <= (policy.as_of - fact.event_timestamp).total_seconds()
                <= policy.window_seconds
            ):
                continue
            try:
                content = json.loads(fact.sanitized_content)
                edge = Edge.model_validate(
                    {key: value for key, value in content.items() if key in Edge.model_fields}
                )
            except (ValueError, TypeError, AttributeError):
                continue
            if edge.resource != fact.resource_id or edge.timestamp != fact.event_timestamp:
                continue
            if edge.resource == state.original_signal.resource_id:
                related.add(edge.target)
            if edge.target == state.original_signal.resource_id:
                related.add(edge.resource)
    return related & gateway.authorized_resources


def plan(
    state: InvestigationState,
    store: SQLiteStore,
    gateway: Gateway,
    policy: Policy,
    assessment: Assessment,
    *,
    limit: int = 5,
) -> InvestigationPlan:
    if assessment is None:
        raise ValueError("assessment required")
    snapshot = build_plan(state, store, gateway, policy, assessment, limit=limit)
    store._record_plan(snapshot)
    return snapshot


def build_plan(
    state: InvestigationState,
    store: SQLiteStore,
    gateway: Gateway,
    policy: Policy,
    assessment: Assessment | None = None,
    *,
    limit: int = 5,
) -> InvestigationPlan:
    """Derive from verified history. The caller owns the persistence transaction."""
    if type(limit) is not int or not 0 <= limit <= 10:
        raise ValueError("invalid planning budget")
    if state.original_signal.resource_id not in gateway.authorized_resources:
        raise ValueError("outside planning scope")
    verified, points = assess_snapshot(state, store, policy)
    if assessment is not None and assessment != verified:
        raise ValueError("assessment does not match authorized snapshot")
    created = datetime.now(UTC)
    calls = list(state.tool_calls)
    candidates, context = _candidates(
        verified, points, created, calls, state.original_signal.resource_id
    )
    support_ids = set(verified.references("support"))
    contrary_ids = set(verified.references("against"))
    context_ids = set(verified.references("context"))
    for hypothesis in state.active_hypotheses:
        if hypothesis.hypothesis_id in {item.hypothesis_id for item in candidates}:
            continue
        if (
            hypothesis.affected_resource not in {None, *gateway.authorized_resources}
            or hypothesis.originating_resource not in {None, *gateway.authorized_resources}
            or not set(hypothesis.test_sources) <= set(OPERATIONS)
            or not set(hypothesis.supporting_evidence_ids) <= support_ids
            or not set(hypothesis.contradictory_evidence_ids) <= contrary_ids
            or not set(hypothesis.contextual_evidence_ids) <= context_ids
        ):
            continue
        candidates.append(
            Candidate.model_validate(
                {
                    **hypothesis.model_dump(),
                    "investigation_id": state.investigation_id,
                    "signal_id": state.original_signal.signal_id,
                    "created_at": created,
                    "assumptions": hypothesis.assumptions,
                    "contextual_ids": hypothesis.contextual_evidence_ids,
                    "alternatives": (),
                    "sources": ("model_proposal",),
                    "priority": "first" if hypothesis.status == "supported" else "secondary",
                    "test_sources": hypothesis.test_sources,
                }
            )
        )
    ids = {item.hypothesis_id for item in candidates}
    candidates = [
        item.model_copy(update={"alternatives": tuple(sorted(ids - {item.hypothesis_id}))})
        for item in candidates
    ]
    context = tuple(sorted(set(context) | {key for h in candidates for key in h.contextual_ids}))
    parameters = {
        "start": (policy.as_of - timedelta(seconds=policy.window_seconds)).isoformat(),
        "end": (policy.as_of + timedelta(microseconds=1)).isoformat(),
    }
    available = []
    options = []
    for resource in sorted(gateway.authorized_resources):
        remaining, requests = gateway.planning_options(state, store, parameters, resource=resource)
        available.append(remaining)
        options.extend(requests)
    remaining = min(available, default=0)
    capacity = min(remaining, limit)
    unavailable = sorted(
        {c.tool_name for c in calls if c.execution_status != ToolExecutionStatus.SUCCESS}
    )
    edges = [row for _, _, row, _ in points if isinstance(row, Edge)]
    if edges:
        options = [
            option
            for option in options
            if not (
                option.operation == "dependencies"
                and option.resource == state.original_signal.resource_id
            )
        ]
    related_resources = {
        edge.resource
        for edge in edges
        if edge.target == state.original_signal.resource_id
        and edge.resource in gateway.authorized_resources
    }
    related_resources.update(
        edge.target
        for edge in edges
        if edge.resource == state.original_signal.resource_id
        and edge.target in gateway.authorized_resources
    )
    related_resources.update(_observed_related_resources(state, store, gateway, policy))
    attempted = {(c.tool_name, c.resource_id) for c in calls}
    actions = _actions(
        [candidate for candidate in candidates],
        options,
        attempted,
        related_resources,
        state.original_signal.resource_id,
        unavailable,
    )[:capacity]
    stops = []
    if verified.incident_status == IncidentStatus.FALSE_ALARM:
        stops.append("false_alarm")
    else:
        if not candidates:
            stops.append("insufficient_evidence")
        if not any(h.status in {"supported", "untested", "investigating"} for h in candidates):
            stops.append("no_supported_candidate")
        if not capacity:
            stops.append("budget_exhausted")
        if len(candidates) > 1 and not any(x.value == "distinguish" for x in actions):
            stops.append("indistinguishable")
        if not actions:
            if unavailable or (
                candidates
                and not any(o.operation in h.test_sources for o in options for h in candidates)
            ):
                stops.append("sources_unavailable")
            elif capacity and candidates:
                stops.append("low_value")
            stops.append("human_input")
        else:
            stops.append("reassess_after_read")
    snapshot = InvestigationPlan(
        investigation_id=state.investigation_id,
        resource=state.original_signal.resource_id,
        assessment=verified,
        policy=policy,
        created_at=created,
        candidates=candidates,
        context=context,
        actions=actions,
        unavailable=unavailable,
        capacity=capacity,
        stops=stops,
    )
    return snapshot
