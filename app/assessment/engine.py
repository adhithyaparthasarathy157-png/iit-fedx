"""Deterministic assessment of a completed gateway collection snapshot."""

import json
from collections import defaultdict

from app.adapters.models import SCHEMAS, Cloud, Edge, Log, Metric, Pipeline, Quality, Schema
from app.assessment.log_failures import (
    classify_log_failure,
    has_terminal_execution_effect,
    mentions_identifier,
)
from app.assessment.models import Assessment, DomainAssessment, Finding, Policy
from app.evidence.store import EvidenceRepository
from app.hypotheses.models import ConfidenceAssessment
from app.schemas.enums import FailureDomain, IncidentStatus, Severity, ToolExecutionStatus
from app.tools.registry import OPERATIONS
from app.workflow.state import InvestigationState


def collect(state, store, policy, gaps):
    """Resolve the full snapshot against persisted calls. Never accept caller-supplied rows."""
    i = state.investigation_id
    calls = store.history(i, limit=257)
    if calls != state.tool_calls:
        raise ValueError("unverified investigation history")
    origins = {c.tool_call_id: c for c in calls}
    ids = {r.evidence_id for r in state.evidence_references}
    if ids != {r.evidence_id for c in calls for r in c.retrieved_evidence}:
        raise ValueError("unverified evidence set")
    if (
        state.missing_evidence
        or state.investigation_errors
        or state.termination_reason
        or any(c.execution_status != ToolExecutionStatus.SUCCESS for c in calls)
    ):
        gaps.add("Collection was partial, unavailable or stopped.")
    signal = state.original_signal
    stale = (policy.as_of - signal.timestamp).total_seconds() > policy.window_seconds
    if stale:
        gaps.add("Signal is outside the assessment window.")
    found = []
    revisions = defaultdict(list)
    for key in sorted(ids):
        fact = store.get(i, key)
        if not fact or fact.tool_call_id not in origins:
            raise ValueError("unverified evidence origin")
        call = origins[fact.tool_call_id]
        if (
            fact.investigation_id != i
            or fact.evidence_id != key
            or fact.resource_id != call.resource_id
            or fact.retrieval_tool != call.tool_name
            or fact.tool_version != call.tool_version
            or key not in {r.evidence_id for r in call.retrieved_evidence}
            or call.operation not in OPERATIONS
            or fact.source_type != OPERATIONS[call.operation][1]
        ):
            raise ValueError("inconsistent evidence provenance")
        if stale:
            continue
        t = fact.event_timestamp
        if (
            t is None
            or t > policy.as_of
            or abs((t - signal.timestamp).total_seconds()) > policy.window_seconds
            or (policy.as_of - t).total_seconds() > policy.window_seconds
        ):
            continue
        # Use the digest-checked diagnostic payload, never unverified metadata fields.
        try:
            data = json.loads(fact.sanitized_content)
            if not isinstance(data, dict):
                raise ValueError
            model = SCHEMAS[call.operation][0]
            row = model.model_validate({k: v for k, v in data.items() if k in model.model_fields})
            if row.timestamp != t or (
                row.resource != fact.resource_id
                and not (isinstance(row, Edge) and row.target == fact.resource_id)
            ):
                raise ValueError
        except (ValueError, RecursionError, OverflowError):
            gaps.add("A normalized observation could not be validated.")
            continue
        if any(
            row.correlations[k] != signal.correlation_ids[k]
            for k in row.correlations.keys() & signal.correlation_ids.keys()
        ):
            continue
        revisions[fact.event_id].append((t, key, row, call.tool_name))
    for versions in revisions.values():
        variants = {(row.model_dump_json(), source) for _, _, row, source in versions}
        if len(variants) > 1:
            gaps.add("Multiple versions of one event require reconciliation.")
        else:
            found.append(versions[0])
    direct_edges = [
        row
        for _, _, row, _ in found
        if isinstance(row, Edge) and signal.resource_id in {row.resource, row.target}
    ]
    related_resources = {
        row.resource if row.target == signal.resource_id else row.target for row in direct_edges
    }
    return sorted(
        point
        for point in found
        if point[2].resource == signal.resource_id
        or (isinstance(point[2], Edge) and point[2] in direct_edges)
        or (
            isinstance(point[2], Cloud)
            and point[2].resource in related_resources
            and point[3] in policy.authoritative_health_sources
        )
    )


def seconds(points):
    return (points[-1][0] - points[0][0]).total_seconds()


def continuous(points, policy):
    return all(
        0 < (b[0] - a[0]).total_seconds() <= policy.max_gap_seconds
        for a, b in zip(points, points[1:], strict=False)
    )


def assess(state: InvestigationState, store: EvidenceRepository, policy: Policy) -> Assessment:
    return assess_snapshot(state, store, policy)[0]


def assess_snapshot(state: InvestigationState, store: EvidenceRepository, policy: Policy):
    """Return the assessment and the exact validated observations used to build it."""
    if (
        len(state.evidence_references) > 256
        or len(state.tool_calls) > 256
        or sum(len(c.retrieved_evidence) for c in state.tool_calls) > 4096
    ):
        raise ValueError("assessment snapshot exceeds limits")
    state = InvestigationState.model_validate(state.model_dump())
    policy = Policy.model_validate(policy.model_dump())
    signal = state.original_signal
    if policy.as_of < signal.timestamp:
        raise ValueError("assessment predates signal")
    gaps = set()
    findings = []
    risks = set()
    impacts = {}
    impact_sources = set()
    shared_event = False
    related = set()
    conflict = False
    reassuring = False
    reassuring_health = False
    covered = set()
    target = signal.source_metadata.get("availability_service")
    candidates = []
    unresolved = False
    groups = defaultdict(list)
    limits = {(m.metric, m.unit): m.upper for m in policy.metrics}

    def note(points, description, role="context", impact=None, severity=Severity.LOW):
        nonlocal shared_event
        findings.append(
            Finding(
                evidence_ids=tuple(p[1] for p in points),
                symptom=description,
                role=role,
                impact=impact,
            )
        )
        if impact:
            keys = {(k, v) for p in points for k, v in p[2].correlations.items()}
            shared_event |= bool(keys & related)
            related.update(keys)
            impact_sources.update(p[3] for p in points)
            impacts[impact] = max(
                impacts.get(impact, Severity.UNKNOWN), severity, key=list(Severity).index
            )

    observations = collect(state, store, policy, gaps)
    for point in observations:
        t, key, row, source = point
        if isinstance(row, Cloud) and row.kind.casefold() in {"availability", "health"}:
            if target and target != row.service:
                continue
            if source in policy.authoritative_health_sources:
                groups[("health", row.service)].append(point)
            else:
                note([point], "Unverified health observation")
                if row.status.casefold() in {"down", "unavailable", "outage"}:
                    risks.add("Possible service unavailability")
                    unresolved = True
                    gaps.add("Authoritative availability check needed.")
        elif isinstance(row, Metric):
            label = json.dumps(row.labels, sort_keys=True)
            groups[("metric", row.metric, row.unit, label)].append(point)
        elif isinstance(row, Pipeline):
            groups[("pipeline", row.pipeline, row.dag, row.run, row.task)].append(point)
        elif isinstance(row, Quality):
            groups[("quality", row.check)].append(point)
        elif isinstance(row, Log):
            groups[("log", row.error_code, tuple(sorted(row.correlations.items())))].append(point)
        elif isinstance(row, Schema):
            groups[("schema", row.dataset, row.table)].append(point)
        else:
            note([point], "Context only. No operational effect established.")

    correlated_cloud_logs = set()
    for _, log_key, log, _source in observations:
        if not isinstance(log, Log) or not log.timestamp:
            continue
        if classify_log_failure(log.message) != (
            FailureDomain.API_DEPENDENCY,
            "API dependency failure",
        ):
            continue
        for _, _edge_key, edge, _edge_source in observations:
            if not isinstance(edge, Edge) or edge.target != log.resource:
                continue
            for _, _cloud_key, cloud, cloud_source in observations:
                if (
                    not isinstance(cloud, Cloud)
                    or cloud_source not in policy.authoritative_health_sources
                    or cloud.status.casefold() not in {"down", "unavailable", "outage"}
                    or cloud.kind.casefold() not in {"availability", "health"}
                    or cloud.resource != edge.resource
                    or edge.target != log.resource
                    or edge.timestamp is None
                    or cloud.timestamp is None
                    or not cloud.timestamp <= log.timestamp <= policy.as_of
                    or not mentions_identifier(log.message, cloud.service)
                ):
                    continue
                correlated_cloud_logs.add(log_key)
    for group, points in groups.items():
        kind = group[0]
        if kind == "schema":
            changed = any(p[2].columns != points[0][2].columns for p in points)
            note(points, "Column definitions changed" if changed else "Schema snapshot")
            if changed:
                risks.add("Possible consumer incompatibility")
            continue
        if kind == "log":
            errors = [
                p for p in points if (p[2].severity or "").lower() in {"error", "fatal", "critical"}
            ]
            recovered = [p for p in points if p[2].payload.get("recovered") is True]
            if errors:
                repeated = any(
                    0 < (p[0] - q[0]).total_seconds() <= policy.max_gap_seconds
                    for p, q in zip(errors[1:], errors, strict=False)
                )
                note(errors, "Concentrated errors" if repeated else "Recorded error", "support")
                unresolved = True
                classified = defaultdict(list)
                for point in errors:
                    classification = classify_log_failure(point[2].message)
                    if classification:
                        domain, label = classification
                        if (
                            domain == FailureDomain.API_DEPENDENCY
                            and point[1] in correlated_cloud_logs
                        ):
                            continue
                        classified[domain, label].append(point)
                    elif has_terminal_execution_effect(point[2].message):
                        note(
                            [point],
                            "Recorded execution halt",
                            "support",
                            "Recorded execution halt",
                            Severity.LOW,
                        )
                for (domain, label), explicit in classified.items():
                    note(
                        explicit,
                        f"Explicit {label}",
                        "support",
                        f"Recorded {label}",
                        Severity.MEDIUM,
                    )
                    candidates.append((domain, explicit, [], f"Explicit {label}", False))
            else:
                note(points, "Warning or informational log only")
            if recovered:
                note(recovered, "Recorded log recovery", "against")
            continue
        if kind == "metric":
            upper = limits.get(group[1:3])
            if upper is None:
                prior = [p for p in points if p[0] < signal.timestamp]
                recent = [p for p in points if p[0] >= signal.timestamp]
                if len(prior) >= 5 and recent and continuous(points, policy):
                    values = [p[2].value for p in prior]
                    if any(not min(values) <= p[2].value <= max(values) for p in recent):
                        note(points, "Outside past sample range only", "support")
                        unresolved = True
                gaps.add("A compatible metric bound is missing.")
                continue
            by_time = defaultdict(list)
            for p in points:
                by_time[p[0]].append(p)
            series = [p[0] for p in by_time.values()]
            if any(len({p[2].value > upper for p in bucket}) > 1 for bucket in by_time.values()):
                conflict = True
                for p in points:
                    note(
                        [p],
                        "Conflicting measurements",
                        "support" if p[2].value > upper else "against",
                    )
                continue
            run = []
            sustained = False
            for p in series:
                if p[2].value <= upper:
                    run = []
                    continue
                if run and not continuous([run[-1], p], policy):
                    run = []
                run.append(p)
                if len(run) >= 3 and seconds(run) >= policy.min_span_seconds:
                    sustained = True
            breaches = [p for p in series if p[2].value > upper]
            healthy = [p for p in series if p[2].value <= upper and p[0] >= signal.timestamp]
            recovered = (
                len(healthy) >= 2
                and healthy[-2:] == series[-2:]
                and continuous(series, policy)
                and seconds(healthy[-2:]) >= policy.min_span_seconds / 2
                and len(breaches) <= 1
                and group[1] in signal.observed_metrics
                and series[0][0] <= signal.timestamp
            )
            if breaches:
                note(
                    breaches,
                    "Sustained metric breach" if sustained else "Isolated or sparse breach",
                    "support",
                    "Sustained metric degradation" if sustained else None,
                    Severity.MEDIUM,
                )
                if not sustained and not recovered:
                    unresolved = True
            if healthy:
                note(healthy, "Within configured upper limit", "against")
            if recovered:
                covered.add(group[1])
            if sustained:
                domain = next(m.domain for m in policy.metrics if (m.metric, m.unit) == group[1:3])
                if domain != FailureDomain.UNKNOWN:
                    candidates.append(
                        (domain, breaches, healthy, "Configured metric degradation", False)
                    )
            continue
        if kind == "health":
            bad = {"unavailable", "down", "outage"}
            good = {"healthy", "available", "up"}
        elif kind == "quality":
            bad = {"fail", "failed", "invalid"}
            good = {"pass", "passed", "valid"}
        else:
            bad = {"failed", "failure", "timed_out", "upstream_failed"}
            good = {"success", "succeeded"}
        failing = []
        passing = []
        for p in points:
            row = p[2]
            status = (row.outcome or "").lower() if kind == "quality" else row.status.lower()
            if status in bad:
                failing.append(p)
            elif status in good:
                passing.append(p)
            elif (
                kind == "quality"
                and type(row.threshold) in {int, float}
                and type(row.observed) in {int, float}
                and (
                    (row.metadata.get("bound") == "upper" and row.observed > row.threshold)
                    or (row.metadata.get("bound") == "lower" and row.observed < row.threshold)
                )
            ):
                note([p], "Recorded quality bound exceeded", "support")
                unresolved = True
            elif kind == "quality" and row.expected is not None and row.observed != row.expected:
                note([p], "Quality expectation mismatch", "support")
                unresolved = True
            elif kind == "pipeline" and status in {
                "delayed",
                "running",
                "retrying",
                "up_for_retry",
            }:
                note([p], "Processing incomplete or retry pending")
                risks.add("Possible processing delay")
                unresolved = True
            else:
                note([p], "No decisive recorded outcome")
        targeted_health = (
            kind == "health" and signal.source_metadata.get("availability_service") == group[1]
        )
        counters = [
            p
            for p in passing
            if (failing and p[0] >= failing[0][0]) or (targeted_health and p[0] >= signal.timestamp)
        ]
        background = [p for p in passing if p not in counters]
        if background:
            note(background, "Successful observation outside the failed episode")
        if counters:
            note(counters, "Recorded successful or healthy state", "against")
        if not failing:
            if counters:
                reassuring = True
                reassuring_health |= kind == "health"
            continue
        disputed = bool({p[0] for p in failing} & {p[0] for p in passing})
        domain = {
            "pipeline": FailureDomain.DATA_PIPELINE,
            "health": FailureDomain.CLOUD_SERVICE,
            "quality": FailureDomain.DATA_QUALITY,
        }[kind]
        candidates.append((domain, failing, counters, f"Recorded {kind} failure", disputed))
        if disputed:
            note(failing, "Simultaneous contradictory outcomes", "support")
            conflict = True
            if kind == "health":
                risks.add("Possible service unavailability")
            continue
        recovered = bool(passing and passing[-1][0] > failing[-1][0])
        if kind == "health":
            start = previous = None
            sustained = False
            down = {p[0] for p in failing}
            for stamp in sorted(down | {p[0] for p in passing}):
                if stamp not in down:
                    start = previous = None
                    continue
                if previous is None or (stamp - previous).total_seconds() > policy.max_gap_seconds:
                    start = stamp
                previous = stamp
                sustained |= (stamp - start).total_seconds() >= policy.critical_outage_seconds
            impact = "Service unavailability"
            severity = Severity.CRITICAL if sustained else Severity.MEDIUM
        elif kind == "quality":
            impact = "Recorded data quality failure"
            severity = Severity.LOW
        else:
            retries = {p[2].retry for p in failing if p[2].retry is not None}
            persistent = len(retries) > 1 and seconds(failing) > 0
            impact = "Pipeline execution failure"
            severity = Severity.HIGH if persistent and not recovered else Severity.MEDIUM
        note(
            failing,
            "Failure followed by recovery" if recovered else "Recorded failure",
            "support",
            impact,
            severity,
        )

    if not findings:
        gaps.add("No usable, recent observations for the signal.")
    if conflict:
        gaps.add("Conflicting observations need reconciliation.")
    if not target and signal.observed_metrics:
        reassuring = set(signal.observed_metrics) <= covered
        if covered and not reassuring:
            gaps.add("Some alerted metrics lack counterevidence.")
    if impacts:
        outcome = IncidentStatus.CONFIRMED
        rationale = "Direct operational evidence supports an incident even if recovery followed."
        corroborated = len(impacts) > 1 and len(impact_sources) > 1 and not shared_event
        confidence = "high" if corroborated and not gaps else "medium"
        severity = max(impacts.values(), key=list(Severity).index)
        if len(impacts) > 1 and len(impact_sources) > 1 and not shared_event:
            severity = max(severity, Severity.HIGH, key=list(Severity).index)
        severity_rationale = (
            f"{severity.value.title()} severity follows observed impacts: "
            f"{', '.join(sorted(impacts))}. "
            "Resource breadth, business criticality and financial impact are not inferred; "
            "duration, data volume and downstream scope remain unstated unless observed."
        )
    elif reassuring and not (unresolved or conflict or gaps):
        outcome = IncidentStatus.FALSE_ALARM
        rationale = (
            "Relevant healthy observations counter the alert without demonstrated disruption."
        )
        confidence = "medium"
        severity = Severity.LOW if reassuring_health else Severity.UNKNOWN
        severity_rationale = (
            "Low severity reflects an authoritative healthy service observation and no "
            "observed operational impact; no incident impact is claimed."
            if reassuring_health
            else "Severity is unknown because the false alarm lacks authoritative service "
            "health evidence and no operational impact was observed."
        )
    else:
        outcome = IncidentStatus.INCONCLUSIVE
        rationale = "Incomplete or conflicting observations prevent a reliable decision."
        gaps.add("Independent confirmation of operational impact needed.")
        confidence = "low"
        severity = Severity.UNKNOWN
        severity_rationale = (
            "Severity is unknown because available observations do not establish "
            "operational impact."
        )
    assessment = Assessment(
        domains=[
            DomainAssessment(
                domain=d,
                support=[p[1] for p in bad],
                against=[p[1] for p in good],
                confidence="low" if disputed or gaps else "medium",
                rationale=reason,
            )
            for d, bad, good, reason, disputed in candidates
        ],
        investigation_id=state.investigation_id,
        signal_id=signal.signal_id,
        incident_status=outcome,
        severity=severity,
        severity_rationale=severity_rationale,
        rationale=rationale,
        confidence=ConfidenceAssessment(
            level=confidence,
            rationale=rationale,
            uncertainty="Incomplete or conflicting coverage"
            if gaps
            else "Limited to observed scope",
        ),
        findings=findings,
        observed_impact=sorted(impacts),
        potential_impact=sorted(risks),
        missing_evidence=sorted(gaps),
        recommended_collection=[
            "Collect a fresh, independent check for the same resource and time."
        ]
        if gaps
        else [],
        limitations=["Single-resource assessment. No cause or downstream propagation inferred."],
    )
    return assessment, observations
