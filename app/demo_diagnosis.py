"""Fictional dispatch incident. All writes are temporary demo setup or local audit data."""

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
from app.workflow.controller import investigate
from app.workflow.diagnose import diagnose, verify_report
from app.workflow.discovery import discover_initial
from app.workflow.state import InvestigationState


def synthetic_context(
    folder, exports, resource, others=(), metadata=None, *, database=None, scoped=False
):
    root = folder / "input"
    root.mkdir()
    sources = []
    scope = [resource, *others]
    for op, rows in exports.items():
        filename = op + ".json"
        sources.append(
            dict(
                source="audit_" + op,
                category=op,
                format="json",
                version="v1",
                location=filename,
                resources=sorted({row.get("resource", resource) for row in rows} or {resource})
                if scoped and op != "dependencies"
                else scope,
            )
        )
        if rows is not None:
            data = [
                {"resource": resource, "timestamp": "2026-04-01T11:00:00Z", **row} for row in rows
            ]
            (root / filename).write_text(json.dumps(data))
    (root / "manifest.json").write_text(json.dumps(dict(sources=sources)))
    store = SQLiteStore(database or folder / "review.db")
    registry = Registry()
    Catalog.load(root).register(registry, root, store.path)
    signal = AbnormalSignal(
        source="probe",
        resource_id=resource,
        message="Check service",
        timestamp="2026-04-01T11:00:00Z",
        source_metadata=metadata or {},
    )
    return signal, store, registry, frozenset(scope)


def prepare(folder, exports, reads, resource="dispatch", others=(), metadata=None):
    signal, store, registry, scope = synthetic_context(folder, exports, resource, others, metadata)
    state = InvestigationState(original_signal=signal)
    gateway = Gateway(state, registry, store, frozenset(scope), Settings(_env_file=None))
    for op, target in reads:
        gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                resource=target,
                tool_id="audit_" + op,
                operation=op,
            )
        )
    return state, store, gateway


def finish(ctx, policy=None, limits=None, traversal=None):
    state, store, gateway = ctx
    policy = policy or Policy(
        as_of="2026-04-01T11:03:00Z", authoritative_health_sources=["audit_cloud"]
    )
    if not state.tool_calls:
        discover_initial(state, store, gateway, policy)
    initial = plan(*ctx, policy, assess(state, store, policy))
    cp = investigate(*ctx, initial, limits)
    result = diagnose(store, cp.investigation_id, state.original_signal, traversal)
    verify_report(store, state.original_signal, result)
    return result


def demo(root):
    job = dict(pipeline="routes", run="noon")
    exports = {
        "pipelines": [
            dict(job, task="extract", status="failed"),
            dict(
                job,
                task="publish",
                upstream=["extract"],
                status="upstream_failed",
                timestamp="2026-04-01T11:01:00Z",
            ),
        ],
        "dependencies": [dict(target="tracking", relationship="data_flow")],
        "logs": [],
    }
    return finish(
        prepare(
            root,
            exports,
            [("pipelines", "dispatch"), ("dependencies", "dispatch")],
            others=["tracking"],
        )
    )


if __name__ == "__main__":
    with TemporaryDirectory() as path:
        print(demo(Path(path)).model_dump_json(indent=2))
