"""Three isolated Task 04 examples using Task 03's offline catalog."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.adapters.catalog import Catalog
from app.assessment.engine import assess
from app.assessment.models import MetricRule, Policy
from app.config import Settings
from app.demo_adapters import SAMPLE
from app.evidence.store import SQLiteStore
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry, ToolRequest
from app.workflow.state import InvestigationState


def demo(directory: Path):
    database = directory / "assessment.db"
    store = SQLiteStore(database)
    registry = Registry()
    Catalog.load(SAMPLE).register(registry, SAMPLE, database)
    root = directory / "monitor"
    root.mkdir()
    (root / "manifest.json").write_text(
        json.dumps(
            {
                "sources": [
                    dict(
                        source="probe",
                        category="metrics",
                        resources=["tracking"],
                        version="v1",
                        format="json",
                        location="probe.json",
                    )
                ]
            }
        )
    )
    samples = [
        dict(
            resource="tracking",
            metric="latency",
            unit="ms",
            value=value,
            timestamp=f"2026-05-04T08:0{minute}:00Z",
        )
        for minute, value in [(4, 410), (5, 190), (6, 180)]
    ]
    (root / "probe.json").write_text(json.dumps(samples))
    Catalog.load(root).register(registry, root, database)
    policy = Policy(
        as_of="2026-05-04T08:06:00Z", metrics=[MetricRule(metric="latency", unit="ms", upper=300)]
    )
    results = []
    for resource, categories in (
        ("transform", ["pipelines", "cloud"]),
        ("tracking", ["metrics"]),
        ("reports", ["logs", "incidents"]),
    ):
        signal = AbnormalSignal(
            source="monitor",
            resource_id=resource,
            timestamp="2026-05-04T08:04:00Z",
            message="Check service operation",
            observed_metrics={"latency": 410} if resource == "tracking" else {},
        )
        state = InvestigationState(original_signal=signal)
        gateway = Gateway(state, registry, store, frozenset({resource}), Settings(_env_file=None))
        for category in categories:
            gateway.execute(
                ToolRequest(
                    investigation_id=state.investigation_id,
                    tool_id="probe" if category == "metrics" else "parcel_" + category,
                    resource=resource,
                    operation=category,
                )
            )
        result = assess(state, store, policy)
        results.append(result)
    return results


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        for result in demo(Path(directory)):
            print(
                json.dumps(
                    dict(
                        outcome=result.incident_status,
                        domains=result.state_update()["failure_domains"],
                        severity=result.severity,
                        support=result.references("support"),
                        against=result.references("against"),
                        observed=result.observed_impact,
                        potential=result.potential_impact,
                        confidence=result.confidence.level,
                        uncertainty=result.confidence.uncertainty,
                        missing=result.missing_evidence,
                        rationale=result.rationale,
                    ),
                    default=str,
                )
            )
