"""Evaluate expanded Level 1 cases without exposing answer labels to runtime."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import synthetic_context
from app.schemas.enums import FailureDomain, IncidentStatus, Severity, VerificationStatus
from app.workflow.application import InvestigationConfiguration, investigate_incident
from app.workflow.execution import Limits

ROOT = Path(__file__).parent / "level1"
POLICY = Policy(as_of="2026-04-01T11:03:00Z", authoritative_health_sources=["audit_cloud"])
BOUNDS = Limits(iterations=4, total_calls=8, seconds=60, records=32)
INITIAL_READS = 1


def _load(filename, root=ROOT):
    records = [
        json.loads(line) for line in (root / filename).read_text(encoding="utf-8-sig").splitlines()
    ]
    ids = [record["id"] for record in records]
    if not records or len(ids) != len(set(ids)):
        raise ValueError(f"empty or duplicate evaluation IDs in {filename}")
    return {record["id"]: record for record in records}


def _execute(case):
    with TemporaryDirectory(prefix="level1-eval-") as folder:
        signal, store, registry, scope = synthetic_context(
            Path(folder), case["exports"], case["resource"], case["others"], case.get("metadata")
        )
        config = InvestigationConfiguration(
            Settings(_env_file=None, reasoning_mode="offline_deterministic"),
            store,
            registry,
            scope,
            POLICY,
            initial_reads=INITIAL_READS,
        )
        report = investigate_incident(signal, config, BOUNDS)
        cp = report.execution
        successful = {
            c.tool_call_id
            for c in store.history(report.investigation_id)
            if c.execution_status == "succeeded"
        }
        native = {
            f.evidence_id: json.loads(f.sanitized_content)["id"]
            for f in store.list_evidence(report.investigation_id, limit=256)
            if f.tool_call_id in successful and f.investigation_id == report.investigation_id
        }
        plan_ids = {step.from_plan for step in cp.steps} | {cp.plan_id}
        eligible_action_options = sum(
            len(plan.actions)
            for plan_id in plan_ids
            if (plan := store.get_plan(report.investigation_id, plan_id)) is not None
        )
    diagnosis = report.diagnosis
    cp = report.execution
    links = []
    cited = []
    for claim in diagnosis.causal_claims:
        cited.extend(
            r.evidence_id for r in claim.supporting_evidence + claim.contradictory_evidence
        )
        if claim.verification_status == VerificationStatus.VERIFIED:
            links.append(
                [
                    claim.role,
                    claim.failure_domain.value,
                    claim.source_resource,
                    claim.target_resource,
                    sorted(native.get(r.evidence_id, "missing") for r in claim.supporting_evidence),
                ]
            )
    return {
        "initial_reads": INITIAL_READS,
        "status": report.incident_status.value,
        "domains": sorted(domain.value for domain in report.failure_domains),
        "severity": report.severity.value,
        "top": next(
            (h.proposed_failure_domain.value for h in diagnosis.alternative_hypotheses), None
        ),
        "root": diagnosis.domain.value if diagnosis.resolution == "supported" else None,
        "links": links,
        "citations": [sum(key in native for key in cited), len(cited)],
        "bounded": cp.usage.iterations <= BOUNDS.iterations
        and cp.usage.tool_calls <= BOUNDS.total_calls
        and len(report.evidence_references) <= BOUNDS.records
        and report.execution_duration_ms <= BOUNDS.seconds * 1000,
        "tool_calls": cp.usage.tool_calls,
        "model_calls": cp.usage.model_calls,
        "duration_ms": report.execution_duration_ms,
        "actions": [[step.resource, step.tool, len(step.evidence)] for step in cp.steps],
        "changed": sum(step.decision_changed for step in cp.steps),
        "hypothesis_events": len(cp.hypothesis_events),
        "evaluated_hypotheses": sum(event.kind == "evaluated" for event in cp.hypothesis_events),
        "no_candidate_events": sum(event.kind == "no_candidate" for event in cp.hypothesis_events),
        "eligible_action_options": eligible_action_options,
        "executed_actions": len(cp.steps),
        "stop": cp.reason,
    }


def _macro_f1(predicted, expected, labels):
    values = []
    for label in labels:
        tp = sum(label in p and label in e for p, e in zip(predicted, expected, strict=True))
        fp = sum(label in p and label not in e for p, e in zip(predicted, expected, strict=True))
        fn = sum(label not in p and label in e for p, e in zip(predicted, expected, strict=True))
        values.append(2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0)
    return round(sum(values) / len(values), 4) if values else 0.0


def run(root=ROOT, dataset="level1-expanded"):
    cases = _load("observations.jsonl", root)
    results = {key: _execute(case) for key, case in cases.items()}
    labels = _load("answers.jsonl", root)  # Labels are read only after every runtime execution.
    if cases.keys() != labels.keys():
        raise ValueError("observation and answer IDs differ")
    ids = list(cases)
    statuses = [IncidentStatus(labels[key]["status"]).value for key in ids]
    domains = [[FailureDomain(item).value for item in labels[key]["domains"]] for key in ids]
    severities = [Severity(labels[key]["severity"]).value for key in ids]
    predicted_domains = [results[key]["domains"] for key in ids]
    domain_universe = sorted({v for row in domains + predicted_domains for v in row})
    root_cases = [key for key in ids if labels[key]["root"] is not None]
    top_cases = [key for key in ids if labels[key]["primary"] is not None]

    def normalize_link(pair):
        case_id, (role, domain, source, target, evidence) = pair
        return case_id, (role, domain, source, target, tuple(sorted(evidence)))

    expected = [normalize_link((key, link)) for key in ids for link in labels[key]["links"]]
    emitted = [normalize_link((key, link)) for key in ids for link in results[key]["links"]]
    roots = [(key, link) for key, link in emitted if link[0] == "originating_root_cause"]
    correct_roots = sum(
        (key, link) in expected and results[key]["root"] == labels[key]["root"]
        for key, link in roots
    )
    actions = [action for result in results.values() for action in result["actions"]]
    metrics = {
        "sample_count": len(ids),
        "detection_agreement": {
            "correct": sum(results[key]["status"] == statuses[i] for i, key in enumerate(ids)),
            "n": len(ids),
        },
        "detection_macro_f1": _macro_f1(
            [[results[key]["status"]] for key in ids],
            [[status] for status in statuses],
            sorted(set(statuses) | {r["status"] for r in results.values()}),
        ),
        "domain_exact_match": {
            "correct": sum(set(predicted_domains[i]) == set(domains[i]) for i in range(len(ids))),
            "n": len(ids),
        },
        "domain_macro_f1": _macro_f1(predicted_domains, domains, domain_universe),
        "severity_agreement": {
            "correct": sum(results[key]["severity"] == severities[i] for i, key in enumerate(ids)),
            "n": len(ids),
        },
        "top_hypothesis": {
            "correct": sum(results[key]["top"] == labels[key]["primary"] for key in top_cases),
            "n": len(top_cases),
        },
        "root_cause": {"correct": correct_roots, "n": len(root_cases)},
        "verified_causal_link": {
            "correct": sum(pair in emitted for pair in expected),
            "n": len(expected),
        },
        "unsupported_root_diagnoses": len(roots) - correct_roots,
        "unexpected_links": [
            pair
            for pair in emitted
            if pair not in expected
            and (pair[1][0] == "originating_root_cause" or len(pair[1][-1]) > 1)
        ],
        "adaptive_cases": sum(bool(r["actions"]) for r in results.values()),
        "adaptive_steps": len(actions),
        "eligible_action_options": sum(r["eligible_action_options"] for r in results.values()),
        "executed_actions": sum(r["executed_actions"] for r in results.values()),
        "steps_with_evidence": sum(bool(a[2]) for a in actions),
        "changed_steps": sum(r["changed"] for r in results.values()),
        "hypothesis_evaluation_events": sum(
            result["hypothesis_events"] for result in results.values()
        ),
        "evaluated_hypotheses": sum(result["evaluated_hypotheses"] for result in results.values()),
        "no_candidate_events": sum(result["no_candidate_events"] for result in results.values()),
        "correctly_inconclusive": {
            "correct": sum(
                results[key]["status"] == labels[key]["status"] == "inconclusive" for key in ids
            ),
            "n": sum(labels[key]["status"] == "inconclusive" for key in ids),
        },
        "citation_validity": {
            "correct": sum(r["citations"][0] for r in results.values()),
            "n": sum(r["citations"][1] for r in results.values()),
        },
        "bounded_investigations": {
            "correct": sum(result["bounded"] for result in results.values()),
            "n": len(results),
        },
        "average_tool_calls": round(
            sum(result["tool_calls"] for result in results.values()) / len(results), 2
        ),
        "average_duration_ms": round(
            sum(result["duration_ms"] for result in results.values()) / len(results), 2
        ),
        "model_calls": sum(result["model_calls"] for result in results.values()),
    }
    return {
        "dataset": dataset,
        "initial_reads": INITIAL_READS,
        "metrics": metrics,
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
