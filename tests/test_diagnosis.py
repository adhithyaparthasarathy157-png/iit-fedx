import json
from uuid import uuid4

import pytest

from app.demo_diagnosis import demo, finish, prepare
from app.tools.registry import ToolRequest
from app.workflow.diagnose import Report, diagnose, verify_report
from app.workflow.reconstruction import Limits

P = dict(pipeline="fleet", task="feed", run="r", status="failed")
C = dict(
    P, task="ship", upstream=["feed"], status="upstream_failed", timestamp="2026-04-01T11:01:00Z"
)
Q = dict(check="range", observed=-3, outcome="failed")


def run(root, rows, **more):
    exports = {"pipelines": rows, **more}
    return finish(prepare(root, exports, [(op, "dispatch") for op in exports]))


def test_local_mechanism(tmp_path):
    report = demo(tmp_path)
    assert report.diagnosis.resolution == "supported"
    assert report.diagnosis.confidence.level == "medium"
    assert len(report.diagnosis.causal_chain) == 1
    assert report.diagnosis.unknown_stages and report.human_review
    assert Report.model_validate_json(report.model_dump_json()) == report
    assert report.impacts[-1].status == "potential"


@pytest.mark.parametrize(
    "change",
    [
        dict(timestamp="2026-04-01T11:00:00Z"),
        dict(timestamp="2026-04-01T10:59:00Z"),
        dict(timestamp=None),
        dict(timestamp="2026-03-01T11:00:00Z"),
        dict(status="failed"),
        dict(upstream=["another"]),
        dict(upstream=["feed", "check"]),
        dict(task="feed"),
        dict(pipeline="alternate"),
        dict(run="later"),
        dict(dag="changed"),
        dict(timestamp="invalid"),
    ],
)
def test_association_is_insufficient(tmp_path, change):
    r = run(tmp_path, [P, {**C, **change}])
    assert r.diagnosis.root_cause_description is None and r.missing_evidence
    assert not r.diagnosis.causal_chain


def test_clock_and_duplicates(tmp_path):
    ctx = prepare(
        tmp_path,
        {"pipelines": [P, dict(C, timestamp="2026-04-01T16:31:00+05:30")]},
        [("pipelines", "dispatch")] * 2,
    )
    r = finish(ctx)
    assert r.diagnosis.resolution == "supported"
    assert [e.timestamp for e in r.timeline] == sorted(e.timestamp for e in r.timeline)
    points = [e for e in r.timeline if e.clock == "event"]
    assert len(points) == 2 and points[-1].timestamp.hour == 11
    assert all(e.collected and e.evidence_references for e in points)
    assert sum(e.clock == "action" for e in r.timeline) == 2


def test_history_and_missing_time(tmp_path):
    r = run(
        tmp_path,
        [],
        incidents=[
            dict(incident="older", affected=["dispatch"], symptoms="missing", diagnosis="invented"),
            dict(incident="legacy", affected=[], symptoms="other", timestamp=None),
        ],
    )
    assert r.diagnosis.resolution == "none" and r.diagnosis.context
    assert any(t.clock == "collection" for t in r.timeline)
    assert "invented" not in r.model_dump_json()


def test_competing(tmp_path):
    r = run(tmp_path, [P, C], quality=[Q])
    assert r.diagnosis.resolution == "competing"
    assert len(r.diagnosis.causal_claims) == 2 and not r.diagnosis.causal_chain


@pytest.mark.parametrize(
    "when,status",
    [("2026-04-01T11:00:00Z", "contradicted"), ("2026-04-01T11:02:00Z", "inconclusive")],
)
def test_recovery_and_dispute(tmp_path, when, status):
    r = run(tmp_path, [P, C, dict(P, status="success", timestamp=when)])
    assert r.diagnosis.contradictory
    assert r.diagnosis.causal_claims[0].verification_status == status
    assert r.diagnosis.root_cause_description is None


def test_revision(tmp_path):
    ctx = prepare(tmp_path, {"pipelines": [dict(P, id="parent"), C]}, [("pipelines", "dispatch")])
    state, _, g = ctx
    path = tmp_path / "input" / "pipelines.json"
    rows = json.loads(path.read_text())
    rows[0]["retry"] = 1
    path.write_text(json.dumps(rows))
    g.execute(
        ToolRequest(
            investigation_id=state.investigation_id,
            resource="dispatch",
            operation="pipelines",
            tool_id="audit_pipelines",
        )
    )
    r = finish(ctx)
    assert any("revision" in gap for gap in r.missing_evidence)
    assert not r.diagnosis.causal_chain


def test_replay_forgery(tmp_path):
    ctx = prepare(tmp_path, {"pipelines": [P, C]}, [("pipelines", "dispatch")])
    r = finish(ctx)
    state, store, _ = ctx
    signal = state.original_signal
    assert (
        diagnose(store, r.investigation_id, signal).diagnosis.diagnosis_id
        == r.diagnosis.diagnosis_id
    )
    with pytest.raises(ValueError):
        diagnose(store, uuid4(), signal)
    with pytest.raises(ValueError):
        diagnose(store, r.investigation_id, signal.model_copy(update={"signal_id": uuid4()}))
    data = r.model_dump()
    data["diagnosis"]["causal_claims"][0]["supporting_evidence"][0]["evidence_id"] = uuid4()
    with pytest.raises(ValueError):
        Report.model_validate(data)
    r.diagnosis.causal_claims[0].description = "unsupported"
    with pytest.raises(ValueError):
        verify_report(store, signal, r)


@pytest.mark.parametrize("depth,nodes,count", [(0, 3, 1), (1, 3, 2), (3, 2, 2), (4, 3, 3)])
def test_graph_bounds(tmp_path, depth, nodes, count):
    exports = {
        "pipelines": [P, dict(C, resource="sink", upstream=["dispatch"])],
        "dependencies": [
            dict(resource=a, target=b, relationship="data_flow")
            for a, b in [("dispatch", "sink"), ("sink", "ui"), ("ui", "dispatch")]
        ],
    }
    ctx = prepare(
        tmp_path,
        exports,
        [
            ("pipelines", "dispatch"),
            ("pipelines", "sink"),
            ("dependencies", "dispatch"),
            ("dependencies", "sink"),
        ],
        others=["sink", "ui"],
    )
    r = finish(ctx, traversal=Limits(depth=depth, nodes=nodes))
    assert len(r.impacts) == len(r.dependency_nodes) == count
    if count > 1:
        assert r.impacts[1].status == "observed_propagation"
    if count == 3:
        assert r.impacts[-1].status == "potential"
        assert "ui" not in r.diagnosis.affected_resources
