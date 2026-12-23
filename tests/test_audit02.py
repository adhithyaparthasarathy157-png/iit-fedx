"""Audit regressions using the existing temporary gateway harness."""

import json
from datetime import timedelta

import pytest
from test_adapters import dataset, setup
from test_assessment import NOW, collect, health, metric, policy, row, run, task

from app.assessment.engine import assess
from app.security.redaction import redact_text


def test_domains_and_transforms(tmp_path):
    cases = {
        "pipelines": [task(), task("success", 1, 45)],
        "quality": [row(check="volume", observed=0, outcome="fail")],
    }
    state, db = collect(tmp_path, cases, repeat=2)
    result = assess(state, db, policy())
    assert set(result.state_update()["failure_domains"]) == {"data_pipeline", "data_quality"}
    domains = {item.domain: item for item in result.domains}
    assert len(domains["data_pipeline"].support) == 1 and domains["data_pipeline"].against
    assert not domains["data_quality"].against
    revised = run(
        tmp_path, {"pipelines": [r | {"run": "alpha"} for r in reversed(cases["pipelines"])]}
    )
    assert revised.domains[0].domain == "data_pipeline" and revised.severity == "medium"
    assert run(tmp_path, {"pipelines": []}).domains == ()


def test_mismatched_service(tmp_path):
    state, db = collect(tmp_path, {"cloud": [health()]})
    state.original_signal.source_metadata = {"availability_service": "unrelated"}
    assert assess(state, db, policy()).incident_status == "inconclusive"


def test_incomplete_alert_coverage(tmp_path):
    state, db = collect(tmp_path, {"metrics": [metric(0, 3), metric(60, 2)]})
    state.original_signal.observed_metrics["loss"] = 80
    assert assess(state, db, policy()).incident_status == "inconclusive"


def test_authorization_masking_preserves_json(tmp_path):
    state, db = collect(
        tmp_path, {"pipelines": [task() | {"message": "Authorization: Digest hidden"}]}
    )
    assert b"hidden" not in db.path.read_bytes()
    assert assess(state, db, policy()).incident_status == "confirmed"


def test_invalid_offset(tmp_path):
    result = run(tmp_path, {"cloud": [health() | {"timestamp": "2026-01-03T11:00:00-00:60"}]})
    assert result.incident_status == "inconclusive"


def test_stale_snapshot_still_checks_integrity(tmp_path):
    state, db = collect(tmp_path, {"cloud": [health()]})
    with db._connection() as conn:
        conn.execute("UPDATE facts SET payload=json_set(payload,'$.sanitized_content','changed')")
    with pytest.raises(ValueError):
        assess(state, db, policy(as_of=NOW + timedelta(hours=1)))


def test_persistent_outage_survives_earlier_isolated_reading(tmp_path):
    samples = [health(t=t) for t in [-780, -600, -480, -360, -240, -120, 0]]
    assert run(tmp_path, {"cloud": samples}).severity == "critical"


def test_disputed_channel_does_not_erase_independent_failure(tmp_path):
    result = run(tmp_path, {"cloud": [health(), health("up")], "pipelines": [task()]})
    assert result.incident_status == "confirmed" and result.severity == "medium"
    assert result.confidence.level != "high" and result.missing_evidence


def test_changed_native_event_is_not_persistence(tmp_path):
    state, db = collect(tmp_path, {"metrics": [metric(0, 40, id="single")]})
    from app.adapters.catalog import Catalog
    from app.config import Settings
    from app.tools.gateway import Gateway
    from app.tools.registry import Registry, ToolRequest
    from app.workflow.state import InvestigationState

    root = next(tmp_path.glob("*/manifest.json")).parent
    registry = Registry()
    Catalog.load(root).register(registry, root, db.path)
    state = InvestigationState(original_signal=state.original_signal)
    gateway = Gateway(state, registry, db, frozenset({"hub"}), Settings(_env_file=None))
    for t in (0, 60, 120):
        (root / "metrics.json").write_text(json.dumps([metric(t, 40, id="single")]))
        gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                tool_id="src_metrics",
                operation="metrics",
                resource="hub",
            )
        )
    assert db.count(state.investigation_id) == 3
    assert assess(state, db, policy()).incident_status == "inconclusive"


def test_loader_delimiters_pages_and_encoding(tmp_path):
    root = dataset(tmp_path, "resource,resource,message\ntracking,tracking,hi", "csv")
    read, _, _, _ = setup(tmp_path, root)
    assert read().error == "invalid_dataset"
    (root / "items.csv").write_bytes(b"\xff")
    assert read().error == "invalid_dataset"
    (root / "items.csv").write_text('resource,message\ntracking,"unfinished')
    assert read().error == "invalid_dataset"
    items = [
        dict(resource="tracking", message=str(i), timestamp="2025-02-02T10:00:00Z")
        for i in range(3)
    ]
    deep = {}
    for _ in range(15):
        deep = {"nested": deep}
    root = dataset(tmp_path, json.dumps([items[0], {}, items[1], deep, items[2]]))
    read, _, db, state = setup(tmp_path, root)
    pages = [read(offset=i, limit=1) for i in range(3)]
    assert [p.next_offset for p in pages] == [1, 2, None]
    assert all(p.invalid_records == 2 for p in pages)
    assert [p.evidence[0] for p in pages] == read().evidence
    assert len(db.history(state.investigation_id)) == 4


def test_synthetic_secret_shapes():
    for text in [
        "password=hidden",
        "api_key=hidden",
        "access_token=hidden",
        "postgres://a:hidden@db/x",
        "hidden@example.org",
    ]:
        assert "hidden" not in redact_text(text)


def test_all_categories_mixed_missing_and_unauthorized(tmp_path):
    from app.adapters.catalog import Catalog, normalize
    from app.adapters.loaders import rows
    from app.demo_adapters import SAMPLE
    from app.evidence.store import SQLiteStore

    total = 0
    for source in Catalog.load(SAMPLE).sources:
        if not source.available:
            continue
        raw = list(rows((SAMPLE / source.location).read_bytes(), source))
        total += len(raw)
        first = normalize(raw[0], source)
        root = dataset(
            tmp_path,
            json.dumps([{}, first.model_dump(mode="json")]),
            resources=source.resources,
            category=source.category,
            source=source.source,
        )
        read, _, db, state = setup(tmp_path, root)

        def request(resource, read=read, source=source):
            return read(source.category, resource, source.source)

        assert request("external").status == "rejected"
        result = request(first.resource)
        assert result.partial and result.invalid_records == 1 and len(result.evidence) == 1
        stored = SQLiteStore(db.path).get(state.investigation_id, result.evidence[0].evidence_id)
        assert stored.event_id and stored.retrieval_tool == source.source
        assert stored.resource_id == first.resource and stored.tool_call_id == result.tool_call_id
        (root / "items.json").unlink()
        assert request(first.resource).error == "source_unavailable"
    assert total == 34


def test_mapped_metric_and_unsupported_domain_reference(tmp_path):
    from uuid import uuid4

    from app.assessment.models import Assessment

    series = [metric(t, 31) for t in (0, 30, 60)]
    result = run(
        tmp_path,
        {"metrics": series},
        metrics=[dict(metric="lag", unit="s", upper=30, domain="infrastructure")],
    )
    assert result.domains[0].domain == "infrastructure"
    forged = result.model_dump()
    forged["domains"][0]["support"] = [uuid4()]
    with pytest.raises(ValueError):
        Assessment.model_validate(forged)
