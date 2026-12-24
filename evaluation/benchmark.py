"""Offline benchmark. Complete both executions before opening the answer key."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal

from app.assessment.models import MetricRule, Policy
from app.demo_diagnosis import finish, prepare
from app.schemas.base import StrictModel
from app.schemas.enums import FailureDomain, IncidentStatus, Severity
from app.workflow.execution import Limits

ROOT = Path(__file__).parent / "v1"
POLICY = Policy(
    as_of="2026-04-01T11:03:00Z",
    authoritative_health_sources=["audit_cloud"],
    metrics=[MetricRule(metric="queue", unit="jobs", upper=80, domain="infrastructure")],
)
LIMITS = Limits(iterations=4, total_calls=8, seconds=60, records=32)


class Input(StrictModel):
    id: str
    split: Literal["development", "validation", "held_out"]
    exports: dict[str, list[dict] | None]
    reads: list[str]
    meta: dict[str, str]


class Answer(StrictModel):
    id: str
    name: str
    status: IncidentStatus
    domains: list[FailureDomain]
    severity: Severity
    expected: list[FailureDomain]
    primary: FailureDomain | None
    cause: list[str]
    uncertainty: str


def load(name, model):
    rows = [model.model_validate_json(line) for line in (ROOT / name).read_text().splitlines()]
    if len({r.id for r in rows}) != len(rows):
        raise ValueError("duplicate evaluation case")
    return {r.id: r for r in rows}


def execute(case, root):
    start = perf_counter()
    ctx = prepare(
        root,
        case.exports,
        [],  # Runtime receives source availability, never a scenario read sequence.
        resource="hub",
        others=["cache"],
        metadata=case.meta,
    )
    report = finish(ctx, POLICY, LIMITS)
    elapsed = round((perf_counter() - start) * 1000, 2)
    state, store, _ = ctx
    facts = store.list_evidence(state.investigation_id, limit=256)
    names = {f.evidence_id: json.loads(f.sanitized_content)["id"] for f in facts}
    d = report.diagnosis
    cp = report.execution
    verified_prerequisite = any(
        claim.role == "proximate_failure"
        and claim.relationship == "failed task -> declared blocked prerequisite"
        and claim.verification_status.value == "verified"
        for claim in d.causal_claims
    )
    with store._connection() as db:
        if (
            db.execute("PRAGMA integrity_check").fetchone()[0] != "ok"
            or db.execute("PRAGMA foreign_key_check").fetchall()
        ):
            raise ValueError("benchmark storage error")
    claims = [[names[r.evidence_id] for r in c.supporting_evidence] for c in d.causal_claims]
    return dict(
        split=case.split,
        status=report.incident_status,
        domains=sorted(report.failure_domains),
        severity=report.severity,
        ranked=[h.proposed_failure_domain for h in d.alternative_hypotheses],
        cause=[names[d.prerequisite_event], names[d.blocked_event]]
        if verified_prerequisite
        and d.prerequisite_event is not None
        and d.blocked_event is not None
        else [],
        evidence=sorted(names.values()),
        citations=sorted(sorted(ids) for ids in claims),
        resolution=d.resolution,
        reason=cp.reason,
        missing=bool(report.missing_evidence),
        calls=cp.usage.tool_calls,
        actions=[s.tool for s in cp.steps],
        facts=len(facts),
        useful=sum(s.changed for s in cp.steps),
        model_calls=cp.usage.model_calls,
        bounded=cp.usage.iterations <= LIMITS.iterations
        and elapsed <= LIMITS.seconds * 1000
        and cp.usage.tool_calls <= LIMITS.total_calls
        and len(facts) <= LIMITS.records
        and all(c.execution_duration_ms <= LIMITS.seconds * 1000 for c in state.tool_calls)
        and cp.usage.model_calls == 0,
        elapsed_ms=elapsed,
    )


def scores(rows, labels):
    counts = {}

    def add(name, passed, n=1):
        pair = counts.setdefault(name, [0, 0])
        pair[0] += int(passed)
        pair[1] += n

    for key, r in rows.items():
        a = labels[key]
        add("tool_attempts", r["calls"])
        add("detection", r["status"] == a.status)
        if a.status == "false_alarm":
            add("false_positive", r["status"] == "confirmed")
        if a.status == "confirmed":
            add("missed_incident", r["status"] != "confirmed")
        add("domains", set(r["domains"]) == set(a.domains))
        add("severity", r["severity"] == a.severity)
        add("hypothesis_recall", len(set(a.expected) & set(r["ranked"])), len(a.expected))
        if a.primary:
            add("top", r["ranked"][:1] == [a.primary])
        if a.cause:
            add("cause", r["cause"] == a.cause)
        else:
            add("abstention", not r["cause"])
            if a.status != "false_alarm":
                add("missing", r["missing"])
        add("link_decision", r["cause"] == a.cause)
        add("unsupported", bool(r["cause"]) and r["cause"] != a.cause, int(bool(r["cause"])))
        add(
            "citations",
            sum(bool(ids) and set(ids) <= set(r["evidence"]) for ids in r["citations"]),
            len(r["citations"]),
        )
        add("changed", r["useful"], len(r["actions"]))
        add("bounded", r["bounded"])
        add("repeated", r["repeated"])
    return counts


def run():
    cases = load("observations.jsonl", Input)
    results = {}
    for key, case in cases.items():
        with TemporaryDirectory() as first, TemporaryDirectory() as second:
            r = execute(case, Path(first))
            other = execute(case, Path(second))
        r["repeated"] = all(r[k] == other[k] for k in r if k != "elapsed_ms")
        results[key] = r
    labels = load("answers.jsonl", Answer)
    if labels.keys() != cases.keys():
        raise ValueError("mismatched evaluation IDs")
    groups = {"overall": scores(results, labels)}
    for group in ("development", "validation", "held_out"):
        groups[group] = scores(
            {k: r for k, r in results.items() if cases[k].split == group}, labels
        )
    for key, r in results.items():
        r["expected"] = labels[key].model_dump(mode="json")
    return dict(
        dataset="v1",
        provider=None,
        seed=None,
        policy=POLICY.model_dump(mode="json"),
        limits=LIMITS.model_dump(),
        scores=groups,
        results=results,
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
