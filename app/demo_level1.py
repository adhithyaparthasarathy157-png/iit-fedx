"""Run a complete synthetic Level 1 investigation through the production workflow."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from app.assessment.models import MetricRule, Policy
from app.config import Settings
from app.demo_diagnosis import synthetic_context
from app.workflow.application import InvestigationConfiguration, investigate_incident

# Offsets are minutes from a site's alert. Every case supplies observations only.
_ALERTS = {
    "schema": (
        "shipment-transformation",
        "Shipment transformation exceeds its failure threshold",
        11,
    ),
    "upstream": ("delivery-dashboard", "Delivery dashboard has missed three refresh windows", 12),
    "permission": ("billing-etl", "Billing export stopped publishing invoices", 13),
    "api": ("shipment-tracking-api", "Tracking requests are failing across regions", 14),
    "quality": ("customer-master", "Customer import failed its validation gate", 15),
    "deployment": ("routing-service", "Route estimates fail on priority shipments", 16),
    "false-alarm": ("analytics-warehouse", "Warehouse availability probe missed a heartbeat", 17),
    "insufficient": ("inventory-sync", "Inventory updates have slowed unexpectedly", 18),
}


def edge(source, target, relationship="data_flow"):
    return dict(resource=source, target=target, relationship=relationship, minute=-10)


def task(name, status, minute, **kwargs):
    return dict(
        pipeline="delivery-refresh",
        run="batch-96",
        task=name,
        status=status,
        minute=minute,
        correlations={"job": "batch-96"},
        **kwargs,
    )


def policy_snapshot(version, minute, allowed):
    return dict(
        version=version,
        environment="production",
        minute=minute,
        settings={"identity": "invoice-writer", "permission": "invoices.write", "allowed": allowed},
        changes={"allowed": allowed},
    )


_CASES = {
    "schema": {
        "logs": [
            dict(minute=-5, severity="INFO", message="Shipment manifest received"),
            dict(
                minute=0,
                severity="ERROR",
                message="SQL transformation failed: unknown column zone in shipments",
            ),
        ],
        "schema": [
            dict(
                dataset="landing",
                table="shipments",
                version=version,
                timestamp=stamp,
                columns=[dict(name=name, type="STRING", nullable=False) for name in cols],
            )
            for version, stamp, cols in [
                ("rev1", "2026-04-01T10:58:00Z", ["shipment_id", "zone"]),
                ("rev2", "2026-04-01T10:59:00Z", ["shipment_id"]),
            ]
        ],
        "repository": [
            dict(
                commit="b84ad2",
                minute=-6,
                files=["shipments.sql"],
                deployments=["warehouse-21"],
                message="Shipment rollup reads shipment_id and zone",
            )
        ],
        "dependencies": [
            edge("raw-shipments", "shipment-transformation"),
            edge("shipment-transformation", "delivery-dashboard"),
        ],
    },
    "upstream": {
        "logs": [
            dict(
                minute=-4,
                severity="ERROR",
                message="refresh_window configuration invalid during dashboard aggregation",
                correlations={"job": "batch-96"},
                payload={"environment": "production", "configuration_version": "cfg-28"},
            )
        ],
        "configuration": [
            dict(
                minute=-6,
                version="cfg-28",
                environment="production",
                settings={"refresh_window": 0},
                changes={"refresh_window": 0},
                correlations={"job": "batch-96"},
            )
        ],
        "pipelines": [
            task("transform", "succeeded", -7, resource="shipment-transformation"),
            task("aggregate", "failed", -3, retry=0),
            task("aggregate", "failed", -2, retry=1),
            task("publish", "upstream_failed", -1, upstream=["aggregate"]),
            task(
                "notify",
                "upstream_failed",
                0,
                resource="notification-service",
                upstream=["delivery-dashboard"],
            ),
        ],
        "dependencies": [
            edge("shipment-transformation", "delivery-dashboard"),
            edge("delivery-dashboard", "notification-service"),
        ],
    },
    "permission": {
        "logs": [
            dict(
                minute=-1,
                severity="ERROR",
                message="Permission denied for invoice export",
                error_code="403",
                payload={
                    "identity": "invoice-writer",
                    "permission": "invoices.write",
                    "policy_version": "iam-42",
                    "environment": "production",
                    "token": "synthetic-mask-check",
                },
            )
        ],
        "configuration": [
            policy_snapshot("iam-41", -8, True),
            policy_snapshot("iam-42", -2, False),
        ],
        "dependencies": [edge("service-identity", "billing-etl", "runtime_dependency")],
    },
    "api": {
        "logs": [
            dict(minute=m, severity="ERROR", message=msg, error_code=code)
            for m, msg, code in [
                (-3, "HTTP 429 rate limit exceeded on tracking requests", "429"),
                (-2, "HTTP 429 rate limit exceeded on tracking requests", "429"),
                (0, "HTTP 503 routing-service provider unavailable during tracking lookup", "503"),
            ]
        ],
        "metrics": [
            dict(metric="request_errors", unit="percent", value=v, minute=m)
            for m, v in [(-4, 1), (-2, 27), (-1, 31), (0, 34)]
        ],
        "cloud": [
            dict(
                resource="routing-service",
                kind="availability",
                service="routing-service",
                status="unavailable",
                minute=-1,
            )
        ],
        "dependencies": [
            edge("routing-service", "shipment-tracking-api", "api_call"),
            edge("shipment-tracking-api", "delivery-dashboard", "api_call"),
        ],
    },
    "quality": {
        "quality": [
            dict(
                minute=-1, check="missing_customer_ids", expected=0, observed=87, outcome="failed"
            ),
            dict(
                minute=-1, check="valid_postcodes", expected=True, observed=True, outcome="passed"
            ),
        ]
    },
    "deployment": {
        "logs": [
            dict(
                minute=-1,
                severity="ERROR",
                message="Runtime exception in priority.py during priority route replay",
                payload={"regression_commit": "c3f529", "deployment": "routing-73"},
            )
        ],
        "repository": [
            dict(
                commit="c3f529",
                files=["priority.py"],
                deployments=["routing-73"],
                message="Change priority scoring",
                minute=-5,
            ),
            dict(commit="d820ea", files=["notes.md"], message="Edit release notes", minute=-2),
        ],
    },
    "false-alarm": {
        "cloud": [
            dict(kind="availability", service="analytics-warehouse", status="available", minute=m)
            for m in (-1, 0, 1)
        ]
    },
    "insufficient": {"logs": []},
}


def run_demo(case_name: str, settings: Settings, *, persist=False):
    """Bind each scenario's source clock and catalog to the common workflow."""
    resource, message, hour = _ALERTS[case_name]
    clock = datetime(2026, 4, 1, hour, tzinfo=UTC)
    exports = {}
    resources = {resource}
    for category, observations in _CASES[case_name].items():
        exports[category] = []
        for observation in observations:
            row = observation.copy()
            moment = clock + timedelta(minutes=row.pop("minute", 0))
            row.setdefault("timestamp", moment.isoformat())
            resources.update([row.get("resource", resource), row.get("target", resource)])
            exports[category].append(row)
    with TemporaryDirectory(prefix="incident-intelligence-") as temporary:
        signal, store, registry, scope = synthetic_context(
            Path(temporary),
            exports,
            resource,
            sorted(resources - {resource}),
            metadata={"availability_service": resource},
            database=settings.database_path if persist else None,
            scoped=True,
        )
        signal = signal.model_copy(
            update={"timestamp": clock, "message": message, "source": "logistics-monitor"}
        )
        policy = Policy(
            as_of=signal.timestamp + timedelta(minutes=3),
            authoritative_health_sources=["audit_cloud"],
            metrics=[
                MetricRule(
                    metric="request_errors", unit="percent", upper=10, domain="api_dependency"
                )
            ],
        )
        report = investigate_incident(
            signal,
            InvestigationConfiguration(settings, store, registry, scope, policy, initial_reads=3),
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
