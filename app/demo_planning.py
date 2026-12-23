"""Temporary fictional sorter exports through the same read-only gateway."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.adapters.catalog import Catalog
from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.evidence.store import SQLiteStore
from app.hypotheses.planner import plan
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry, ToolRequest
from app.workflow.state import InvestigationState


def scenario(directory: Path, exports, reads, resource="sorter", budget=20):
    root = directory / "exports"
    root.mkdir()
    sources = []
    for category, rows in exports.items():
        name = category + ".json"
        sources.append(
            dict(
                source="feed_" + category,
                category=category,
                resources=[resource],
                version="v1",
                format="json",
                location=name,
            )
        )
        if rows is not None:
            (root / name).write_text(
                json.dumps(
                    [
                        dict({"timestamp": "2026-04-01T11:00:00Z", "resource": resource}, **r)
                        for r in rows
                    ]
                )
            )
    (root / "manifest.json").write_text(json.dumps({"sources": sources}))
    store = SQLiteStore(directory / "plans.db")
    registry = Registry()
    Catalog.load(root).register(registry, root, store.path)
    state = InvestigationState(
        original_signal=AbnormalSignal(
            source="monitor",
            resource_id=resource,
            timestamp="2026-04-01T11:00:00Z",
            message="Output delay",
        )
    )
    gateway = Gateway(
        state,
        registry,
        store,
        frozenset({resource}),
        Settings(_env_file=None, investigation_max_tool_calls=budget),
    )
    for op in reads:
        gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                resource=resource,
                operation=op,
                tool_id="feed_" + op,
            )
        )
    policy = Policy(as_of="2026-04-01T11:03:00Z", authoritative_health_sources=["feed_cloud"])
    return state, store, gateway, policy, assess(state, store, policy)


def demo(directory):
    run = dict(pipeline="route", run="morning")
    exports = {
        "pipelines": [
            dict(run, status="failed"),
            dict(run, status="success", timestamp="2026-04-01T11:02:00Z"),
        ],
        "quality": [dict(check="address", observed=14, outcome="failed")],
        "schema": [],
        "configuration": [],
        "logs": [],
    }
    return plan(*scenario(directory, exports, ["pipelines", "quality"]))


if __name__ == "__main__":
    with TemporaryDirectory() as root:
        result = demo(Path(root))
        print(result.assessment.incident_status, result.assessment.severity)
        for h in result.candidates:
            print(h.priority, h.proposed_failure_domain, h.description, h.confidence.rationale)
            print("Support", *h.supporting_evidence_ids, "Against", *h.contradictory_evidence_ids)
            print("Missing", *h.required_additional_evidence)
        for action in result.actions:
            print(action.request.tool_id, action.reason, action.expected_evidence)
        print(*result.stops, "Cause remains unverified.")
