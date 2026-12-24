"""Bounded chronology and impact over gateway-owned evidence."""

import json
from collections import defaultdict, deque
from typing import Literal
from uuid import uuid5

from pydantic import AwareDatetime, Field

from app.adapters.models import SCHEMAS, Edge, Pipeline, Quality
from app.dependencies.models import DependencyEdge, DependencyNode
from app.evidence.models import EvidenceReference
from app.hypotheses.models import ConfidenceAssessment
from app.schemas.base import StrictModel
from app.schemas.enums import DependencyRelationship, ToolExecutionStatus
from app.security.redaction import REDACTED
from app.timeline.models import TimelineEvent


def same_execution(left: Pipeline, right: Pipeline):
    """A redaction placeholder cannot serve as a join key."""
    if (left.pipeline, left.dag, left.run) != (right.pipeline, right.dag, right.run):
        return False
    for r in (left, right):
        identifiers = [r.pipeline, r.dag, r.run, r.task, *r.upstream, *r.correlations.values()]
        if any(REDACTED in v for v in identifiers if v):
            return False
    return all(
        left.correlations[k] == right.correlations[k]
        for k in left.correlations.keys() & right.correlations.keys()
    )


def refs(keys):
    return [EvidenceReference(evidence_id=k) for k in sorted(set(keys))]


class Limits(StrictModel, frozen=True):
    depth: int = Field(default=3, ge=0, le=8, strict=True)
    nodes: int = Field(default=24, ge=1, le=64, strict=True)


class Event(TimelineEvent):
    source: str
    kind: str
    status: Literal["observed", "excluded", "context", "disputed", "failed"]
    clock: Literal["event", "collection", "signal", "action"]
    collected: AwareDatetime | None = None


class Impact(StrictModel):
    resource: str
    status: Literal["direct", "potential", "concurrent_failure", "observed_propagation"]
    evidence: list[EvidenceReference] = Field(min_length=1)


def reconstruct(state, store, plan, points):
    signal = state.original_signal
    events = [
        Event(
            event_id=signal.signal_id,
            timestamp=signal.timestamp,
            source="intake",
            resource_id=signal.resource_id,
            description="Reported anomaly",
            clock="signal",
            kind="signal",
            status="observed",
        )
    ]
    gaps = set(plan.assessment.missing_evidence)
    roles = defaultdict(set)
    for finding in plan.assessment.findings:
        for key in finding.evidence_ids:
            roles[key].add(finding.symptom)
    for call in state.tool_calls:
        events.append(
            Event(
                event_id=call.tool_call_id,
                source=call.tool_name,
                resource_id=call.resource_id,
                timestamp=call.started_at,
                kind="read",
                clock="action",
                description=f"{call.operation} {call.execution_status.value}",
                status=(
                    "failed"
                    if call.execution_status != ToolExecutionStatus.SUCCESS
                    else "observed"
                    if call.retrieved_evidence
                    else "context"
                ),
                collected=call.ended_at,
                evidence_references=call.retrieved_evidence,
            )
        )
    facts = store.list_evidence(state.investigation_id, limit=257)
    if {f.evidence_id for f in facts} != {r.evidence_id for r in state.evidence_references}:
        raise ValueError("inconsistent evidence snapshot")
    versions = defaultdict(set)
    copies = defaultdict(list)
    for f in facts:
        versions[f.event_id].add((f.content_integrity_hash, f.event_timestamp))
        copies[(f.event_id, f.content_integrity_hash, f.event_timestamp)].append(f.evidence_id)
    valid = {key: row for _, key, row, _ in points}
    calls = {c.tool_call_id: c for c in state.tool_calls}
    rows = {}
    for f in facts:
        k = f.evidence_id
        equivalent = copies[(f.event_id, f.content_integrity_hash, f.event_timestamp)]
        if k != equivalent[0]:
            continue
        op = calls[f.tool_call_id].operation
        t = f.event_timestamp
        note = None
        row = valid.get(k)
        if calls[f.tool_call_id].execution_status != ToolExecutionStatus.SUCCESS:
            note = "Incomplete retrieval cannot verify a causal claim."
        elif not t:
            note = "Missing event time. Positioned by collection only."
        elif len(versions[f.event_id]) > 1:
            note = "Ambiguous revisions of a single event."
        elif not 0 <= (plan.policy.as_of - t).total_seconds() <= plan.policy.window_seconds:
            note = "Outside replay window."
        elif t > f.retrieved_at:
            note = "Event clock ahead of collection."
        elif row is None and (f.resource_id != signal.resource_id or op == "dependencies"):
            try:
                data = json.loads(f.sanitized_content)
                model = SCHEMAS[op][0]
                row = model.model_validate(
                    {name: value for name, value in data.items() if name in model.model_fields}
                )
                resources = {row.resource}
                if isinstance(row, Edge):
                    resources.add(row.target)
                if (
                    f.resource_id not in resources
                    or row.timestamp != t
                    or any(
                        row.correlations[x] != signal.correlation_ids[x]
                        for x in row.correlations.keys() & signal.correlation_ids.keys()
                    )
                ):
                    raise ValueError
            except (ValueError, AttributeError):
                note = "Unverified resource or event."
        elif row is None:
            note = "Observation outside verified signal scope."
        if note:
            gaps.add(note)
        else:
            rows[k] = row
        symptoms = sorted(roles[k])
        status = "excluded" if note else "observed" if symptoms else "context"
        if not note and any("conflict" in s.lower() or "contradict" in s for s in symptoms):
            status = "disputed"
        events.append(
            Event(
                event_id=k,
                source=f.retrieval_tool,
                kind=op,
                resource_id=row.resource if row else f.resource_id,
                timestamp=t or f.retrieved_at,
                description=" / ".join(symptoms) or f"Retrieved {op} observation",
                clock="event" if t else "collection",
                collected=f.retrieved_at,
                timestamp_uncertainty_note=note,
                status=status,
                evidence_references=refs(equivalent),
            )
        )
    events.sort(key=lambda e: (e.timestamp, e.clock, e.event_id))
    times = sorted({r.timestamp for r in rows.values() if r.resource == signal.resource_id})
    for before, after in zip(times, times[1:], strict=False):
        if (after - before).total_seconds() > plan.policy.max_gap_seconds:
            gaps.add(f"Observation gap between {before.isoformat()} and {after.isoformat()}.")
    return events, rows, gaps


def dependencies(plan, rows, limits, gaps):
    root = plan.resource

    def node(name):
        return DependencyNode(
            node_id=uuid5(plan.investigation_id, name), resource_name=name, resource_type="resource"
        )

    nodes = {root: node(root)}
    edges = []
    impacts = []
    support = [k for k in plan.assessment.references("support") if k in rows]
    if plan.assessment.incident_status != "confirmed" or not support:
        return list(nodes.values()), edges, impacts
    impacts.append(Impact(resource=root, status="direct", evidence=refs(support)))
    queue = deque([(root, 0, support)])
    links = sorted(((r.resource, r.target, k, r) for k, r in rows.items() if isinstance(r, Edge)))
    for src, dst, key, edge in links:
        if not any(r.resource == src and not isinstance(r, Edge) for r in rows.values()):
            continue
        if dst != root or src == dst or not limits.depth or len(nodes) >= limits.nodes:
            continue
        nodes.setdefault(src, node(src))
        edges.append(
            DependencyEdge(
                source_node_id=nodes[src].node_id,
                target_node_id=nodes[root].node_id,
                relationship_type=DependencyRelationship._value2member_map_.get(
                    edge.relationship, DependencyRelationship.OTHER
                ),
                evidence_references=refs([key]),
                relationship_confidence=ConfidenceAssessment(
                    level="medium", rationale="Recorded upstream topology only."
                ),
            )
        )
    while queue:
        name, depth, path = queue.popleft()
        for src, dst, key, edge in links:
            if src != name or src == dst:
                continue
            if depth >= limits.depth or (dst not in nodes and len(nodes) >= limits.nodes):
                gaps.add("Dependency traversal truncated.")
                continue
            new = dst not in nodes
            nodes.setdefault(dst, node(dst))
            relation = DependencyRelationship._value2member_map_.get(
                edge.relationship, DependencyRelationship.OTHER
            )
            edges.append(
                DependencyEdge(
                    source_node_id=nodes[src].node_id,
                    target_node_id=nodes[dst].node_id,
                    relationship_type=relation,
                    evidence_references=refs([key]),
                    relationship_confidence=ConfidenceAssessment(
                        level="medium", rationale="Recorded topology only."
                    ),
                )
            )
            if not new:
                continue
            failed = [
                k
                for k, r in rows.items()
                if r.resource == dst
                and (
                    isinstance(r, Pipeline)
                    and r.status in {"failed", "upstream_failed", "timed_out"}
                    or isinstance(r, Quality)
                    and r.outcome == "failed"
                )
            ]
            status = "concurrent_failure" if failed else "potential"
            if any(
                isinstance(rows[k], Pipeline)
                and rows[k].status == "upstream_failed"
                and rows[k].upstream == [src]
                and edge.timestamp <= rows[k].timestamp
                and any(
                    isinstance(rows[f], Pipeline)
                    and rows[f].resource == src
                    and rows[f].status == "failed"
                    and same_execution(rows[f], rows[k])
                    and not any(
                        isinstance(r, Pipeline)
                        and r.resource in {src, dst}
                        and r.pipeline == rows[k].pipeline
                        and r.run == rows[k].run
                        and r.status.casefold() in {"success", "succeeded"}
                        for r in rows.values()
                    )
                    and rows[f].timestamp < rows[k].timestamp
                    for f in path
                )
                for k in failed
            ):
                status = "observed_propagation"
            else:
                gaps.add("Downstream propagation requires direct confirmation.")
            evidence = [*path, key, *failed]
            impacts.append(Impact(resource=dst, status=status, evidence=refs(evidence)))
            queue.append((dst, depth + 1, evidence))
    return list(nodes.values()), edges, impacts
