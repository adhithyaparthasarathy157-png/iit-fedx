"""Run a complete synthetic Level 1 investigation through the production workflow."""

from __future__ import annotations

import argparse
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import synthetic_context
from app.workflow.application import InvestigationConfiguration, investigate_incident

_TIME = "2026-04-01T11:00:00Z"
_CASES = {
    "schema": {
        "logs": [
            {
                "timestamp": "2026-04-01T11:00:00Z",
                "severity": "ERROR",
                "message": "SQL transformation failed: unknown column zone in shipments",
            }
        ],
        "schema": [
            {
                "dataset": "landing",
                "table": "shipments",
                "version": version,
                "timestamp": timestamp,
                "columns": columns,
            }
            for version, timestamp, columns in (
                (
                    "rev1",
                    "2026-04-01T10:58:00Z",
                    [
                        {"name": "shipment_id", "type": "STRING", "nullable": False},
                        {"name": "zone", "type": "STRING", "nullable": True},
                    ],
                ),
                (
                    "rev2",
                    "2026-04-01T10:59:00Z",
                    [{"name": "shipment_id", "type": "STRING", "nullable": False}],
                ),
            )
        ],
    },
    "upstream": {
        "dependencies": [
            {"target": "shipment_feed", "relationship": "data_flow"},
            {"target": "dispatch_board", "relationship": "data_flow"},
        ],
        "pipelines": [
            {"pipeline": "sort", "run": "r1", "task": "extract", "status": "failed"},
            {
                "pipeline": "sort",
                "run": "r1",
                "task": "publish",
                "upstream": ["extract"],
                "status": "upstream_failed",
                "timestamp": "2026-04-01T11:01:00Z",
            },
        ],
    },
    "permission": {
        "logs": [
            {
                "timestamp": "2026-04-01T11:01:00Z",
                "severity": "ERROR",
                "error_code": "403",
                "payload": {"token": "synthetic-mask-check"},
                "message": "Permission denied for service role",
            }
        ]
    },
    "false-alarm": {
        "cloud": [
            {
                "kind": "availability",
                "service": "warehouse",
                "status": "available",
                "timestamp": _TIME,
            }
        ]
    },
    "insufficient": {"logs": []},
}


def run_demo(case_name: str, settings: Settings, *, persist=False):
    """Select observations only. Every demo uses the same intake and read policy."""
    exports = _CASES[case_name]
    resource = "coldchain"
    with TemporaryDirectory(prefix="incident-intelligence-") as temporary:
        signal, store, registry, scope = synthetic_context(
            Path(temporary),
            exports,
            resource,
            ("shipment_feed", "dispatch_board"),
            metadata={"availability_service": "warehouse"},
            database=settings.database_path if persist else None,
        )
        policy = Policy(
            as_of=signal.timestamp + timedelta(minutes=3),
            authoritative_health_sources=["audit_cloud"],
        )
        report = investigate_incident(
            signal,
            InvestigationConfiguration(settings, store, registry, scope, policy, initial_reads=1),
        )
        if persist:
            store.save_report(report)
    return report


def _run(case_name: str, mode: str):
    return run_demo(case_name, Settings(_env_file=None, reasoning_mode=mode))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case",
        choices=tuple(_CASES),
        default="schema",
        help="select synthetic source observations only",
    )
    parser.add_argument(
        "--mode",
        choices=("offline_deterministic", "simulated_ai", "ai_assisted"),
        default="offline_deterministic",
    )
    parser.add_argument("--json", type=Path, help="write the serialized report to this path")
    options = parser.parse_args(argv)
    report = _run(options.case, options.mode)
    payload = report.model_dump_json(indent=2)
    if options.json:
        options.json.parent.mkdir(parents=True, exist_ok=True)
        options.json.write_text(payload + "\n", encoding="utf-8")
    print("signal", report.original_signal.model_dump_json())
    print(f"case={options.case} mode={report.execution.reasoning_mode}")
    print(
        f"incident={report.incident_status} severity={report.severity} "
        f"domain={[domain.value for domain in report.failure_domains]}"
    )
    print(f"root cause={report.diagnosis.root_cause_description or 'unverified'}")
    print(f"proximate cause={report.diagnosis.proximate_cause or 'none verified'}")
    print(
        f"confidence={report.diagnosis.confidence.level}: {report.diagnosis.confidence.rationale}"
    )
    print(
        "steps",
        [(step.tool, step.status.value, str(step.call_id)) for step in report.execution.steps],
    )
    print(
        "reads",
        [
            (event.source, event.status, len(event.evidence_references))
            for event in report.timeline
            if event.kind == "read"
        ],
    )
    print(
        "hypotheses",
        [
            (
                item.proposed_failure_domain.value,
                item.status.value,
                len(item.supporting_evidence_ids),
            )
            for item in report.diagnosis.alternative_hypotheses
        ],
    )
    print("decisions", report.diagnosis.decision_summaries)
    print("evidence", [str(reference.evidence_id) for reference in report.evidence_references])
    print("timeline", [(event.kind, event.status, event.resource_id) for event in report.timeline])
    print(
        "dependencies",
        [
            (edge.relationship_type.value, len(edge.evidence_references))
            for edge in report.dependency_edges
        ],
    )
    print("missing", report.missing_evidence)
    print(
        "usage",
        {
            "tools": report.execution.usage.tool_calls,
            "models": report.execution.usage.model_calls,
            "tokens": report.execution.usage.token_usage
            + report.execution.usage.estimated_token_usage,
            "duration_ms": report.execution_duration_ms,
            "termination": report.execution.reason,
        },
    )
    if options.json:
        print(f"JSON report written to {options.json}")
    else:
        print(payload)


if __name__ == "__main__":
    main()
