"""Verify a narrow operational cause, or retain alternatives without asserting a cause."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid5

from pydantic import AwareDatetime, model_validator

from app.adapters.models import Pipeline
from app.assessment.engine import assess_snapshot
from app.assessment.models import Assessment
from app.evidence.models import EvidenceReference
from app.evidence.store import SQLiteStore
from app.hypotheses.models import ConfidenceAssessment
from app.hypotheses.plan import Candidate
from app.schemas.enums import FailureDomain
from app.schemas.signal import AbnormalSignal
from app.workflow.controller import _digest, _history
from app.workflow.diagnosis import CausalClaim, RootCauseDiagnosis
from app.workflow.execution import Checkpoint
from app.workflow.reconstruction import (
    Event,
    Impact,
    Limits,
    dependencies,
    reconstruct,
    refs,
    same_execution,
)
from app.workflow.report import IncidentReport
from app.workflow.state import InvestigationState


class Diagnosis(RootCauseDiagnosis):
    prerequisite_event: UUID | None = None
    blocked_event: UUID | None = None
    diagnosis_id: UUID
    investigation_id: UUID
    signal_id: UUID
    created: AwareDatetime
    domain: FailureDomain
    resolution: Literal["supported", "competing", "inconclusive", "none"]
    contradictory: list[EvidenceReference]
    context: list[EvidenceReference]
    assumptions: list[str]
    alternative_hypotheses: list[Candidate]
    unknown_stages: list[str]


class Report(IncidentReport):
    diagnosis: Diagnosis
    timeline: list[Event]
    impacts: list[Impact]
    assessment: Assessment
    execution: Checkpoint
    next_checks: list[str]
    human_review: bool
    limitations: list[str]
    traversal: Limits

    @model_validator(mode="after")
    def consistent(self):
        d = self.diagnosis
        known = {r.evidence_id for r in self.evidence_references}
        cited = {r.evidence_id for r in d.context + d.contradictory}
        cited.update(r.evidence_id for impact in self.impacts for r in impact.evidence)
        cited.update(k for f in self.assessment.findings for k in f.evidence_ids)
        cited.update(k for s in self.execution.steps for k in s.evidence)
        cited.update(k for h in d.alternative_hypotheses for k in h.contextual_ids)
        if (
            not cited <= known
            or self.investigation_id != d.investigation_id
            or self.execution.investigation_id != self.investigation_id
            or self.assessment.investigation_id != self.investigation_id
            or self.original_signal.signal_id != d.signal_id
            or self.assessment.signal_id != d.signal_id
            or (d.resolution == "supported") != (d.verification_status == "verified")
            or (
                d.resolution == "supported"
                and (
                    not d.prerequisite_event
                    or not d.blocked_event
                    or d.prerequisite_event == d.blocked_event
                    or {d.prerequisite_event, d.blocked_event}
                    != {r.evidence_id for r in d.supporting_evidence}
                )
            )
            or (d.root_cause_description is not None) != (d.resolution == "supported")
            or (d.resolution == "supported" and (not d.causal_chain or d.contradictory))
        ):
            raise ValueError("unsupported report")
        return self


def _links(plan, rows, gaps):
    """Only a scheduler-declared single prerequisite can explain a blocked task."""
    a = plan.assessment
    support = set(a.references("support"))
    claims = []
    for candidate in plan.candidates:
        pro = set(candidate.supporting_evidence_ids)
        against = set(candidate.contradictory_evidence_ids)
        disputed = any(
            rows[k].timestamp == rows[j].timestamp
            for k in pro
            for j in against
            if k in rows and j in rows
        )
        status = "contradicted" if disputed else "inconclusive" if against else "unverified"
        evidence = pro
        description = candidate.description
        pairs = set()
        if candidate.proposed_failure_domain == "data_pipeline":
            for k in pro:
                child = rows.get(k)
                if not isinstance(child, Pipeline) or child.status.lower() != "upstream_failed":
                    continue
                for j in pro:
                    parent = rows.get(j)
                    if (
                        isinstance(parent, Pipeline)
                        and parent.status.lower() in {"failed", "failure", "timed_out"}
                        and parent.task
                        and child.task
                        and child.task != parent.task
                        and child.upstream == [parent.task]
                        and same_execution(parent, child)
                        and parent.timestamp < child.timestamp
                    ):
                        pairs.add((j, k))
        if (
            len(pairs) == 1
            and not gaps
            and not against
            and len(plan.candidates) == 1
            and a.incident_status == "confirmed"
            and support == set(next(iter(pairs)))
        ):
            status = "verified"
            description = (
                "Failure of the sole prerequisite blocked its dependent task in the same run."
            )
            evidence = set(next(iter(pairs)))
        claims.append(
            CausalClaim(
                claim_id=uuid5(candidate.hypothesis_id, "mechanism"),
                description=description,
                supporting_evidence=refs(evidence),
                contradictory_evidence=refs(against),
                verification_status=status,
                uncertainty="The initiating defect is unknown."
                if status == "verified"
                else "Observed association only. Check mechanism and alternatives.",
            )
        )
    if len(claims) == 1 and claims[0].verification_status == "verified":
        return claims, next(iter(pairs))
    return claims, (None, None)


def diagnose(
    store: SQLiteStore, investigation_id: UUID, signal: AbnormalSignal, limits: Limits | None = None
) -> Report:
    cp = store.checkpoint(investigation_id)
    if (
        not cp
        or cp.outcome == "running"
        or cp.pending
        or cp.signal_digest != _digest(signal.model_dump(mode="json"))
    ):
        raise ValueError("terminal verified investigation required")
    p = store.get_plan(investigation_id, cp.plan_id)
    calls = store.history(investigation_id, limit=257)
    if (
        not p
        or cp.plan_digest != _digest(p.model_dump(mode="json"))
        or _history(calls) != cp.history_digest
        or len(calls) != cp.call_count
    ):
        raise ValueError("snapshot mismatch")
    keys = {r.evidence_id for c in calls for r in c.retrieved_evidence}
    state = InvestigationState(
        investigation_id=investigation_id,
        original_signal=signal,
        budget=cp.budget,
        usage=cp.usage,
        tool_calls=calls,
        evidence_references=refs(keys),
        missing_evidence=["Incomplete"] if cp.incomplete else [],
    )
    a, points = assess_snapshot(state, store, p.policy)
    if a != p.assessment:
        raise ValueError("assessment mismatch")
    limits = Limits.model_validate(limits.model_dump()) if limits else Limits()
    timeline, rows, gaps = reconstruct(state, store, p, points)
    if cp.outcome == "interrupted" or cp.reason in {"budget_exhausted", "deadline_exceeded"}:
        gaps.add("Execution stopped before investigation could finish.")
    claims, (parent, child) = _links(p, rows, gaps)
    nodes, edges, impacts = dependencies(p, rows, limits, gaps)
    verified = bool(claims and claims[0].verification_status == "verified")
    resolution = (
        "supported"
        if verified
        else "competing"
        if len(claims) > 1
        else "inconclusive"
        if claims
        else "none"
    )
    if not verified and a.incident_status != "false_alarm":
        gaps.add("A directly evidenced failure mechanism is missing.")
    if verified:
        gaps.add("Underlying reason for prerequisite failure is unknown.")
    gap_list = sorted(gaps)
    did = uuid5(investigation_id, str(cp.plan_id))
    d = Diagnosis(
        prerequisite_event=parent,
        blocked_event=child,
        diagnosis_id=did,
        investigation_id=investigation_id,
        signal_id=signal.signal_id,
        created=datetime.now(UTC),
        domain="data_pipeline" if verified else "unknown",
        root_cause_description=claims[0].description if verified else None,
        resolution=resolution,
        verification_status="verified" if verified else "inconclusive",
        causal_claims=claims,
        causal_chain=[claims[0].claim_id] if verified else [],
        affected_resources=[x.resource for x in impacts if x.status != "potential"],
        supporting_evidence=refs(a.references("support")),
        contradictory=refs(a.references("against")),
        context=refs(a.references("context")),
        alternative_hypotheses=p.candidates,
        assumptions=["Scheduler prerequisite identifiers are local to a run."]
        if verified
        else sorted({v for h in p.candidates for v in h.assumptions}),
        unknown_stages=["initiating defect"] + ([] if verified else ["propagation mechanism"]),
        missing_evidence=gap_list,
        confidence=ConfidenceAssessment(
            level="medium" if verified else "low" if claims else "unknown",
            rationale="Explicit scheduler linkage within one run."
            if verified
            else "No unique verified mechanism.",
            uncertainty="No calibrated probability.",
        ),
    )
    reason = {
        "false_alarm": "completed",
        "budget_exhausted": "budget_exhausted",
        "deadline_exceeded": "budget_exhausted",
        "authorization_rejected": "security_policy_rejected",
        "human_input": "manual_stop",
    }.get(cp.reason, "tool_failure" if cp.outcome == "interrupted" else "insufficient_evidence")
    # Minimize raw intake and never render retrieved narratives.
    intake = AbnormalSignal(
        signal_id=signal.signal_id,
        timestamp=signal.timestamp,
        resource_id=p.resource,
        source="intake",
        message="Abnormal signal",
    )
    return Report(
        incident_id=uuid5(did, "report"),
        investigation_id=investigation_id,
        original_signal=intake,
        incident_status=a.incident_status,
        severity=a.severity,
        failure_domains=a.state_update()["failure_domains"],
        diagnosis=d,
        assessment=a,
        timeline=timeline,
        impacts=impacts,
        dependency_nodes=nodes,
        dependency_edges=edges,
        evidence_references=refs(keys),
        missing_evidence=gap_list,
        execution=cp,
        traversal=limits,
        investigation_summary=f"{a.incident_status} on {p.resource}. {a.rationale}",
        usage_summary=cp.usage,
        termination_reason=reason,
        human_review=a.incident_status != "false_alarm",
        next_checks=sorted(
            set(a.recommended_collection)
            | {x.expected_evidence for x in p.actions}
            | ({"Inspect the failed prerequisite run."} if verified else set())
        ),
        limitations=[
            "Offline replay. Source clock precision and independence are unknown.",
            "Topology alone cannot establish propagation.",
        ],
    )


def verify_report(store: SQLiteStore, signal: AbnormalSignal, report: Report):
    """Validate submissions by replay. A schema alone cannot establish factual truth."""
    expected = diagnose(store, report.investigation_id, signal, report.traversal)
    if report != expected.model_copy(
        update={
            "diagnosis": expected.diagnosis.model_copy(update={"created": report.diagnosis.created})
        }
    ):
        raise ValueError("unsupported incident report")
