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
    assert report.diagnosis.resolution == "inconclusive"
    assert report.diagnosis.root_cause_description is None
    assert "prerequisite blocked" in report.diagnosis.proximate_cause
    assert report.diagnosis.confidence.level == "medium"
    assert report.diagnosis.causal_chain
    assert report.diagnosis.causal_claims[-1].role == "proximate_failure"
    assert report.diagnosis.unresolved_cause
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
    assert r.diagnosis.resolution == "inconclusive"
    assert r.diagnosis.proximate_cause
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
    assert len(r.diagnosis.alternative_hypotheses) >= 2
    assert any(claim.verification_status == "verified" for claim in r.diagnosis.causal_claims)


@pytest.mark.parametrize(
    "when,status",
    [("2026-04-01T11:00:00Z", "contradicted"), ("2026-04-01T11:02:00Z", "inconclusive")],
)
def test_recovery_and_dispute(tmp_path, when, status):
    r = run(tmp_path, [P, C, dict(P, status="success", timestamp=when)])
    assert r.diagnosis.contradictory
    pipeline_link = next(
        claim
        for claim in r.diagnosis.causal_claims
        if claim.relationship == "failed task -> declared blocked prerequisite"
    )
    assert pipeline_link.verification_status == status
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


def test_schema_change_plus_explicit_missing_column_verifies_origin(tmp_path):
    exports = {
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
        "logs": [
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "ERROR",
                "message": "SQL transformation failed: unknown column zone in shipments",
            }
        ],
    }
    context = prepare(tmp_path, exports, [("schema", "dispatch"), ("logs", "dispatch")])
    report = finish(context)

    root = next(
        claim for claim in report.diagnosis.causal_claims if claim.role == "originating_root_cause"
    )
    assert report.diagnosis.resolution == "supported"
    assert report.diagnosis.verification_status == "verified"
    assert root.failure_domain == "schema_contract"
    assert root.relationship == "schema change -> transformation column failure"
    assert len(root.supporting_evidence) == 3
    assert report.diagnosis.originating_resource == "dispatch"
    assert any("Observation gap" in gap for gap in report.missing_evidence)
    assert report.diagnosis.confidence.level == "medium"
    assert Report.model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize(
    "message,second_dataset,expected",
    [
        ("SQL transformation failed: unknown column zone in archive.shipments", None, False),
        ('SQL transformation failed: unknown column zone in "landing"."shipments"', None, True),
        ("SQL transformation failed: unknown column zone in shipments", "archive", False),
    ],
)
def test_schema_cause_requires_unambiguous_dataset_table_identity(
    tmp_path, message, second_dataset, expected
):
    def versions(dataset):
        return [
            {
                "dataset": dataset,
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
        ]

    schemas = versions("landing")
    if second_dataset:
        schemas.extend(versions(second_dataset))
    report = run(
        tmp_path,
        [],
        schema=schemas,
        logs=[{"timestamp": "2026-04-01T11:02:00Z", "severity": "ERROR", "message": message}],
    )
    roots = [
        claim for claim in report.diagnosis.causal_claims if claim.role == "originating_root_cause"
    ]
    assert bool(roots) is expected
    assert (report.diagnosis.resolution == "supported") is expected
    if expected:
        assert "landing.shipments" in roots[0].description


def test_later_correlated_recovery_does_not_erase_verified_schema_origin(tmp_path):
    correlation = {"job": "job-77"}
    exports = {
        "schema": [
            {
                "dataset": "landing",
                "table": "shipments",
                "version": version,
                "timestamp": timestamp,
                "correlations": correlation,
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
        "logs": [
            {
                "timestamp": "2026-04-01T11:01:00Z",
                "severity": "ERROR",
                "message": "SQL transformation failed: unknown column zone in shipments",
                "correlations": correlation,
            },
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "INFO",
                "message": "shipment job recovered; retry succeeded",
                "correlations": correlation,
                "payload": {"status": "succeeded"},
            },
        ],
    }
    context = prepare(tmp_path, exports, [("schema", "dispatch"), ("logs", "dispatch")])
    report = finish(context)

    root = next(
        claim for claim in report.diagnosis.causal_claims if claim.role == "originating_root_cause"
    )
    assert report.diagnosis.resolution == "supported"
    assert root.verification_status == "verified"
    _, store, _ = context
    assert any(
        "recovered" in item.sanitized_content
        for item in store.list_evidence(report.investigation_id, limit=32)
    )


def test_configuration_change_requires_explicit_setting_failure(tmp_path):
    report = run(
        tmp_path,
        [],
        configuration=[
            {
                "version": "cfg2",
                "environment": "prod",
                "settings": {"timeout_ms": 900},
                "changes": {"timeout_ms": 900},
                "timestamp": "2026-04-01T10:59:00Z",
            }
        ],
        logs=[
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "ERROR",
                "message": "timeout_ms configuration mismatch rejected",
                "payload": {"environment": "prod", "configuration_version": "cfg2"},
            }
        ],
    )
    assert report.diagnosis.resolution == "supported"
    assert any(
        claim.role == "originating_root_cause" and claim.failure_domain == "configuration"
        for claim in report.diagnosis.causal_claims
    )
    assert len(report.diagnosis.causal_chain) >= 1


def test_schema_type_change_requires_matching_table_and_types(tmp_path):
    report = run(
        tmp_path,
        [],
        schema=[
            {
                "dataset": "raw",
                "table": "parcels",
                "version": "r8",
                "columns": [{"name": "tracking_code", "type": "STRING", "nullable": False}],
                "timestamp": "2026-04-01T10:58:00Z",
            },
            {
                "dataset": "raw",
                "table": "parcels",
                "version": "r9",
                "columns": [{"name": "tracking_code", "type": "INTEGER", "nullable": False}],
                "timestamp": "2026-04-01T10:59:00Z",
            },
        ],
        logs=[
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "ERROR",
                "message": (
                    "Projection rejected for parcels: expected STRING for tracking_code, "
                    "found INTEGER"
                ),
            }
        ],
    )
    assert report.diagnosis.resolution == "supported"
    assert "tracking_code changed from STRING to INTEGER" in report.diagnosis.root_cause_description


def test_configuration_cause_requires_matching_environment_and_version(tmp_path):
    report = run(
        tmp_path,
        [],
        configuration=[
            {
                "version": "cfg2",
                "environment": "prod",
                "settings": {"timeout_ms": 900},
                "changes": {"timeout_ms": 900},
                "timestamp": "2026-04-01T10:59:00Z",
            }
        ],
        logs=[
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "ERROR",
                "message": "timeout_ms configuration mismatch rejected",
                "payload": {"environment": "staging", "configuration_version": "cfg1"},
            }
        ],
    )
    assert report.diagnosis.root_cause_description is None
    assert report.diagnosis.resolution in {"inconclusive", "none"}


def test_missing_event_timestamp_cannot_break_root_cause_analysis(tmp_path):
    report = run(
        tmp_path,
        [],
        configuration=[
            {
                "version": "cfg2",
                "environment": "prod",
                "settings": {"timeout_ms": 900},
                "changes": {"timeout_ms": 900},
                "timestamp": None,
            }
        ],
        logs=[
            {
                "timestamp": None,
                "severity": "ERROR",
                "message": "timeout_ms configuration mismatch rejected",
                "payload": {"environment": "prod", "configuration_version": "cfg2"},
            }
        ],
    )
    assert report.diagnosis.root_cause_description is None
    assert report.diagnosis.resolution in {"inconclusive", "none"}


def test_upstream_dependency_degradation_is_joined_from_authorized_resource(tmp_path):
    exports = {
        "dependencies": [
            {
                "resource": "provider",
                "target": "dispatch",
                "relationship": "data_flow",
                "timestamp": "2026-04-01T10:58:00Z",
            }
        ],
        "cloud": [
            {
                "resource": "provider",
                "service": "warehouse",
                "kind": "health",
                "status": "unavailable",
                "timestamp": "2026-04-01T10:59:00Z",
            }
        ],
        "logs": [
            {
                "resource": "dispatch",
                "timestamp": "2026-04-01T11:01:00Z",
                "severity": "ERROR",
                "message": "warehouse provider unavailable during shipment read",
            }
        ],
    }
    ctx = prepare(
        tmp_path,
        exports,
        [("dependencies", "provider"), ("cloud", "provider"), ("logs", "dispatch")],
        resource="dispatch",
        others=["provider"],
    )
    report = finish(ctx)
    root = next(
        claim for claim in report.diagnosis.causal_claims if claim.role == "originating_root_cause"
    )
    assert report.diagnosis.resolution == "supported"
    assert root.failure_domain == "cloud_service"
    assert root.source_resource == "provider" and root.target_resource == "dispatch"
    assert len(root.supporting_evidence) == 3


def test_latest_upstream_health_state_controls_outage_causality(tmp_path):
    exports = {
        "dependencies": [
            {
                "resource": "provider",
                "target": "dispatch",
                "relationship": "data_flow",
                "timestamp": "2026-04-01T10:58:00Z",
            }
        ],
        "cloud": [
            {
                "resource": "provider",
                "service": "warehouse",
                "kind": "health",
                "status": "unavailable",
                "timestamp": "2026-04-01T10:59:00Z",
            },
            {
                "resource": "provider",
                "service": "warehouse",
                "kind": "health",
                "status": "healthy",
                "timestamp": "2026-04-01T11:00:00Z",
            },
            {
                "resource": "provider",
                "service": "warehouse",
                "kind": "health",
                "status": "unavailable",
                "timestamp": "2026-04-01T11:00:30Z",
            },
        ],
        "logs": [
            {
                "resource": "dispatch",
                "timestamp": "2026-04-01T11:01:00Z",
                "severity": "ERROR",
                "message": "warehouse provider unavailable during shipment read",
            }
        ],
    }
    ctx = prepare(
        tmp_path,
        exports,
        [("dependencies", "provider"), ("cloud", "provider"), ("logs", "dispatch")],
        resource="dispatch",
        others=["provider"],
    )
    report = finish(ctx)
    assert any(
        claim.role == "originating_root_cause"
        and claim.failure_domain == "cloud_service"
        and claim.verification_status == "verified"
        for claim in report.diagnosis.causal_claims
    )


def test_temporal_deployment_without_explicit_error_reference_is_not_root_cause(tmp_path):
    report = run(
        tmp_path,
        [],
        repository=[
            {
                "commit": "release-2",
                "message": "deployment completed",
                "files": ["service.py"],
                "timestamp": "2026-04-01T10:59:00Z",
            }
        ],
        logs=[
            {
                "timestamp": "2026-04-01T11:02:00Z",
                "severity": "ERROR",
                "message": "runtime exception after a deployment",
            }
        ],
    )
    assert report.diagnosis.resolution == "inconclusive"
    assert report.diagnosis.root_cause_description is None
    assert report.diagnosis.proximate_cause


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
