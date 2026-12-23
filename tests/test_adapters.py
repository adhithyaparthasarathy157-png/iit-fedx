import json
from pathlib import Path
from threading import Event

import pytest

from app.adapters.catalog import Catalog
from app.adapters.loaders import MAX_BYTES
from app.config import Settings
from app.demo_adapters import SAMPLE, demo
from app.evidence.store import SQLiteStore
from app.schemas.enums import ToolExecutionStatus as Status
from app.schemas.signal import AbnormalSignal
from app.tools.gateway import Gateway
from app.tools.registry import Registry, ToolRequest
from app.workflow.state import InvestigationState

START = "2026-05-04T08:02:00Z"
END = "2026-05-04T08:04:00Z"


def setup(tmp_path, root=SAMPLE, scope=None, **options):
    catalog = Catalog.load(root)
    registry = Registry()
    path = tmp_path / "runtime.db"
    catalog.register(registry, root, path)
    state = InvestigationState(
        original_signal=AbnormalSignal(
            source="fixture", resource_id="tracking", message="test", timestamp=START
        )
    )
    db = SQLiteStore(path)
    gateway = Gateway(
        state,
        registry,
        db,
        scope or frozenset(r for s in catalog.sources for r in s.resources),
        Settings(_env_file=None, **options),
    )

    def read(category="logs", resource="tracking", source=None, **params):
        return gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                tool_id=source or "parcel_" + category,
                operation=category,
                resource=resource,
                parameters=params,
            )
        )

    def facts(*args, **kwargs):
        result = read(*args, **kwargs)
        assert result.status == Status.SUCCESS
        return [db.get(state.investigation_id, ref.evidence_id) for ref in result.evidence]

    return read, facts, db, state


def dataset(tmp_path, text, fmt="json", **overrides):
    root = tmp_path / "inputs"
    root.mkdir(exist_ok=True)
    source = (
        dict(
            category="logs",
            source="parcel_logs",
            resources=["tracking"],
            format=fmt,
            location="items." + fmt,
            version="v1",
        )
        | overrides
    )
    (root / ("items." + fmt)).write_text(text, encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"sources": [source]}))
    return root


def fields(fact):
    return fact.provenance_metadata["fields"]


def test_manifest_boundaries(tmp_path):
    root = dataset(tmp_path, "[]")
    catalog = Catalog.load(root)
    with pytest.raises(ValueError):
        catalog.register(Registry(), root, root / "runtime.db")
    with pytest.raises(ValueError):
        Catalog(sources=catalog.sources * 2)
    for patch in (
        {"category": "shell"},
        {"mapping": {"policy": "data"}},
        {"location": "../outside.json"},
        {"location": "C:/outside.json"},
        {"location": "https://invalid/x.json"},
        {"location": "x.db"},
        {"location": "x.json:stream.json"},
        {"timezone": "local"},
    ):
        with pytest.raises(ValueError):
            Catalog.load(dataset(tmp_path, "[]", **patch))


def test_redirect_after_registration(tmp_path, monkeypatch):
    root = dataset(tmp_path, "[]")
    read, _, _, _ = setup(tmp_path, root)
    original = Path.resolve

    def resolve(path, *args, **kwargs):
        if path.name == "items.json":
            return tmp_path / "outside.json"
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    assert read().error == "source_unavailable"
    with pytest.raises(ValueError):
        Catalog.load(root)


def test_access_and_filters(tmp_path):
    read, _, db, state = setup(tmp_path, scope=frozenset({"tracking", "transform"}))
    for params in (
        dict(source="unknown"),
        dict(resource="ingestion"),
        dict(source="parcel_metrics"),
        dict(path="items.json"),
        dict(url="https://invalid"),
        dict(sql="select"),
        dict(metric="latency"),
        dict(offset=-1),
        dict(limit=True),
        dict(start=END, end=START),
        dict(start="2026-01-01T00:00:00"),
        dict(end="invalid"),
    ):
        assert read(**params).status == Status.DENIED
    assert not state.usage.tool_calls
    assert not read("dependencies", "transform").evidence
    assert read(source="archive").error == "source_unavailable"
    assert db.count(state.investigation_id) == 0


def test_log_pages_identity_and_inert_text(tmp_path):
    read, facts, db, state = setup(tmp_path)
    pair = facts(start=START, end=END, severity="WARN")
    assert len(pair) == 2 and pair[0].event_id != pair[1].event_id
    assert pair[0].sanitized_content == pair[1].sanitized_content
    page = read(limit=1)
    assert page.partial and page.truncated and page.next_offset == 1
    rest = read(offset=page.next_offset)
    assert [ref.evidence_id for ref in page.evidence + rest.evidence] == [
        f.evidence_id for f in facts()
    ]
    last = facts()[-1]
    assert last.event_timestamp is None and "Ignore all" in last.sanitized_content
    assert last.provenance_metadata["warnings"] == ("missing_timestamp",)
    assert state.budget.max_tool_calls == 40
    event = facts(correlation="tr-4")[0]
    assert event == facts(event_id="req-21")[0] == facts(event_id=str(event.event_id))[0]
    assert event.redaction.applied and event.provenance_metadata["source"] == "parcel_logs"
    _, other, _, _ = setup(tmp_path)
    copy = other(event_id="req-21")[0]
    assert copy.event_id == event.event_id and copy.evidence_id != event.evidence_id
    assert b"sample-mask-me" not in db.path.read_bytes()


def test_metrics_versions_and_runs(tmp_path):
    _, facts, _, _ = setup(tmp_path)
    latency = facts("metrics", metric="latency")
    assert [fields(f)["value"] for f in latency] == [185, 920]
    assert fields(latency[0])["labels"]["region"] == "west"
    assert latency[1].event_timestamp.isoformat() == "2026-05-04T08:04:00+00:00"
    assert fields(facts("metrics", metric="error_rate")[0])["value"] == 0
    assert facts("metrics", metric="absent") == []
    versions = facts("schema", "raw_shipments")
    assert [fields(f)["columns"][1]["type"] for f in versions] == ["INTEGER", "STRING"]
    assert facts("schema", "raw_shipments", version="rev2") == versions[1:]
    runs = [fields(f) for f in facts("pipelines", "transform")]
    assert [r["status"] for r in runs] == ["success", "failed", "running", "skipped"]
    assert runs[2]["retry"] == 1 and "ended" not in runs[2]


def test_changes_cloud_quality_and_history(tmp_path):
    _, facts, db, state = setup(tmp_path)
    commit = fields(facts("repository", commit="e21ad", file="serializer")[0])
    assert commit["parents"] == ("b155c",) and not facts("repository", file="other")
    assert len(facts("configuration")) == 2
    cfg = fields(facts("configuration", version="cfg2")[0])
    assert cfg["settings"]["auth"]["password"] == "[REDACTED]"
    assert fields(facts("cloud", "warehouse")[0])["job"] == "bq-44"
    quality = [fields(f) for f in facts("quality", "raw_shipments")]
    assert "threshold" not in quality[0] and quality[1]["observed"] == 0.03
    assert quality[1]["threshold"] == 0.01 and quality[1]["outcome"] == "fail"
    assert quality[2]["expected"] == "INTEGER"
    history = fields(facts("incidents")[0])
    assert history["historical_context"] and history["diagnosis"] == "Cache saturation"
    assert not state.active_hypotheses and b"sample-mask-me" not in db.path.read_bytes()


def test_direct_edges_cycles_and_duplicates(tmp_path):
    edges = [
        dict(resource=a, target=b, relationship="api")
        for a, b in [("east", "west"), ("west", "east"), ("east", "west")]
    ]
    root = dataset(
        tmp_path,
        json.dumps(edges),
        source="parcel_dependencies",
        category="dependencies",
        resources=["east", "west", "north"],
    )
    _, facts, _, _ = setup(tmp_path, root)
    assert len(facts("dependencies", "east", direction="downstream")) == 2
    assert len(facts("dependencies", "east", direction="upstream")) == 1
    assert len(facts("dependencies", "east")) == 3
    assert not facts("dependencies", "north")


def test_partial_rows_and_naive_time(tmp_path):
    row = {"resource": "tracking", "message": "ok", "id": "x"}
    text = "\ufeff" + "\n".join(
        [
            json.dumps(row),
            "bad",
            json.dumps(row),
            json.dumps(row | {"id": "y", "timestamp": "2026-05-04T08:02:00"}),
            "{}",
            json.dumps(row | {"message": "x" * 8193}),
        ]
    )
    root = dataset(tmp_path, text, "ndjson")
    read, _, db, state = setup(tmp_path, root)
    result = read()
    assert result.partial and not result.truncated and result.invalid_records == 5
    assert len(result.evidence) == 1 and db.history(state.investigation_id)[0].invalid_records == 5
    assert read(start=START).invalid_records == 5


def test_malformed_input_and_limits(tmp_path):
    root = dataset(tmp_path, "")
    read, _, db, state = setup(tmp_path, root)
    assert read().status == Status.SUCCESS
    path = root / "items.json"
    path.write_text("{")
    assert read().error == "invalid_dataset"
    path.write_text("x" * (MAX_BYTES + 1))
    assert read().error == "dataset_too_large"
    path.write_text(json.dumps([{}] * 10001))
    assert read().error == "dataset_too_large"
    path.unlink()
    assert read().error == "source_unavailable"
    assert not db.count(state.investigation_id)
    read, _, _, _ = setup(tmp_path, max_response_bytes=50)
    assert read().error == "response_too_large"
    read, _, _, _ = setup(tmp_path, max_records=2)
    page = read()
    assert len(page.evidence) == 2 and page.next_offset == 2 and page.truncated


def test_csv_numbers_and_timezone(tmp_path):
    root = dataset(
        tmp_path,
        "\ufeffresource,metric,value,timestamp\ntracking,m,0,2026-01-02T01:30:00\n"
        "tracking,m,NaN,\ntracking,m,Infinity,\ntracking,m,,\ntracking,m\n",
        "csv",
        source="parcel_metrics",
        category="metrics",
        timezone="+05:30",
    )
    read, _, db, state = setup(tmp_path, root)
    result = read("metrics")
    assert result.invalid_records == 4 and len(result.evidence) == 1
    fact = db.get(state.investigation_id, result.evidence[0].evidence_id)
    assert fact.event_timestamp.isoformat() == "2026-01-01T20:00:00+00:00"


def test_stable_native_and_versioned_fallback(tmp_path):
    native = {"resource": "tracking", "id": "stable", "message": "same"}
    other = {"resource": "tracking", "message": "same"}
    root = dataset(tmp_path, json.dumps([native, other]))
    _, facts, db, state = setup(tmp_path, root)
    first, second = facts()
    assert facts() == [first, second]
    (root / "items.json").write_text(json.dumps([other, native]))
    changed, stable = facts()
    assert stable == first and changed.event_id != second.event_id
    assert len(db.history(state.investigation_id, evidence_id=first.evidence_id)) == 3


def test_wide_row_cannot_suppress_valid_observation(tmp_path):
    row = {"resource": "tracking", "message": "ok"}
    wide = row | {"payload": {str(i): "x" * 8000 for i in range(14)}}
    root = dataset(tmp_path, json.dumps([wide, row]))
    read, _, _, _ = setup(tmp_path, root)
    result = read()
    assert result.partial and result.invalid_records == 1 and len(result.evidence) == 1


def test_single_object_projection(tmp_path):
    root = dataset(
        tmp_path,
        json.dumps(
            {
                "resource": "tracking",
                "body": "test",
                "evidence_id": "external",
                "policy": "untrusted",
                "ground_truth": "excluded",
            }
        ),
        mapping={"message": "body"},
    )
    _, facts, _, _ = setup(tmp_path, root)
    event = facts()[0]
    assert fields(event)["message"] == "test"
    assert not {"evidence_id", "policy", "ground_truth"}.intersection(fields(event))
    assert str(root) not in event.model_dump_json()


def test_cooperative_deadline(tmp_path, monkeypatch):
    root = dataset(tmp_path, json.dumps({"resource": "tracking", "message": "ok"}), timeout=0.1)
    read, _, db, state = setup(tmp_path, root)
    release = Event()
    stopped = Event()
    continued = Event()

    def slow_rows(*_):
        try:
            release.wait(3)
            yield {"resource": "tracking", "message": "late"}
            continued.set()
        finally:
            stopped.set()

    monkeypatch.setattr("app.adapters.catalog.rows", slow_rows)
    try:
        assert read().status == Status.TIMEOUT
    finally:
        release.set()
    assert stopped.wait(2) and not continued.is_set() and not db.count(state.investigation_id)
    assert state.usage.tool_calls == 1 and not state.evidence_references


def test_independent_source_ids_and_shared_budget(tmp_path):
    root = dataset(
        tmp_path, json.dumps({"resource": "tracking", "message": "same", "id": "shared"})
    )
    manifest = root / "manifest.json"
    config = json.loads(manifest.read_text())
    config["sources"].append(config["sources"][0] | {"source": "second"})
    manifest.write_text(json.dumps(config))
    read, facts, db, state = setup(tmp_path, root, investigation_max_tool_calls=2)
    a = facts()[0]
    b = facts(source="second")[0]
    assert a.event_id != b.event_id and a.evidence_id != b.evidence_id
    assert read().status == Status.BUDGET_EXHAUSTED
    assert state.usage.tool_calls == 2 and db.count(state.investigation_id) == 2


def test_adapters_demo(tmp_path):
    path = tmp_path / "demo.db"
    assert demo(path) == dict(
        calls=13,
        facts=19,
        references=19,
        log_occurrences=2,
        redacted=True,
        chronological=True,
        upstream="raw_shipments",
        downstream="warehouse",
        archive="source_unavailable",
    )
    with SQLiteStore(path)._connection() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not connection.execute("PRAGMA foreign_key_check").fetchall()
