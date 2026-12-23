"""Offline retrieval and provenance verification for the shipment sample."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from app.adapters.catalog import Catalog
from app.config import Settings
from app.evidence.store import SQLiteStore
from app.schemas.enums import ToolExecutionStatus as Status
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry, ToolRequest
from app.workflow.state import InvestigationState

SAMPLE = Path(__file__).resolve().parents[1] / "evaluation" / "datasets" / "sample_platform"


def demo(path: Path):
    catalog = Catalog.load(SAMPLE)
    registry = Registry()
    catalog.register(registry, SAMPLE, path)
    state = InvestigationState(
        original_signal=AbnormalSignal(
            source="monitor",
            resource_id="tracking",
            message="Latency sample",
            timestamp="2026-05-04T08:05:00Z",
        )
    )
    scope = frozenset(r for s in catalog.sources for r in s.resources)
    i = state.investigation_id
    gateway = Gateway(state, registry, SQLiteStore(path), scope, Settings(_env_file=None))

    def fetch(category, resource, **params):
        result = gateway.execute(
            ToolRequest(
                investigation_id=i,
                tool_id="parcel_" + category,
                operation=category,
                resource=resource,
                parameters=params,
            )
        )
        if result.status != Status.SUCCESS or not result.evidence:
            raise RuntimeError(f"{category} retrieval failed")
        return result.evidence

    window = dict(start="2026-05-04T08:04:00Z", end="2026-05-04T08:05:00Z")
    first = fetch("logs", "tracking", **window)
    fetch("metrics", "tracking", metric="latency")
    fetch("schema", "raw_shipments")
    fetch("pipelines", "transform")
    fetch("repository", "tracking")
    fetch("configuration", "tracking")
    fetch("cloud", "warehouse")
    fetch("quality", "raw_shipments")
    fetch("incidents", "tracking")
    upstream = fetch("dependencies", "transform", direction="upstream")
    downstream = fetch("dependencies", "transform", direction="downstream")
    repeated = fetch("logs", "tracking", **window)
    missing = gateway.execute(
        ToolRequest(investigation_id=i, tool_id="archive", operation="logs", resource="tracking")
    )
    reopened = SQLiteStore(path)
    facts = reopened.list_evidence(i)
    log = reopened.get(i, first[0].evidence_id)
    links = reopened.history(i, evidence_id=log.evidence_id)
    times = [f.event_timestamp for f in facts if f.event_timestamp]
    if (
        len(first) != 1
        or first != repeated
        or len(links) != 2
        or times != sorted(times)
        or missing.error != "source_unavailable"
        or not log.redaction.applied
        or len(facts) != len(state.evidence_references)
        or reopened.history(i) != state.tool_calls
        or any("sample-mask-me" in f.model_dump_json() for f in facts)
    ):
        raise RuntimeError("sample verification failed")

    def endpoint(refs, key):
        return reopened.get(i, refs[0].evidence_id).provenance_metadata["fields"][key]

    return dict(
        calls=len(state.tool_calls),
        facts=len(facts),
        references=len(state.evidence_references),
        log_occurrences=len(links),
        redacted=log.redaction.applied,
        chronological=True,
        upstream=endpoint(upstream, "upstream"),
        downstream=endpoint(downstream, "downstream"),
        archive=missing.error,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(json.dumps(demo(Path(directory) / "evidence.db")))
