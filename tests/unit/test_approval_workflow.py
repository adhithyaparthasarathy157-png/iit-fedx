"""Exercise the persisted, read-only Level 2 human review workflow."""

import sqlite3
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient

from app.config import Settings
from app.evidence.store import SQLiteStore
from app.main import create_app


def client_for(path: Path) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, database_path=path / "approval.db")))


def test_package_is_grounded_versioned_exportable_and_reviewable(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    report_response = client.post("/demos/schema")
    assert report_response.status_code == 201
    report = report_response.json()
    investigation_id = report["investigation_id"]
    plan = client.get(f"/investigations/{investigation_id}/remediation")
    assert plan.status_code == 200
    assert plan.json()["eligibility"] == "eligible"
    evidence = {item["evidence_id"] for item in report["evidence_references"]}
    assert set(plan.json()["recommendation"]["evidence_ids"]) <= evidence

    created = client.post(f"/investigations/{investigation_id}/approval-packages")
    assert created.status_code == 201
    package = created.json()
    assert package["review_status"] == "pending_review"
    repeat = client.post(f"/investigations/{investigation_id}/approval-packages")
    assert repeat.status_code == 200
    assert repeat.json()["package_id"] == package["package_id"]

    exported_json = client.get(f"/approval-packages/{package['package_id']}/export?format=json")
    assert exported_json.status_code == 200
    assert exported_json.json()["package_id"] == package["package_id"]
    exported_markdown = client.get(
        f"/approval-packages/{package['package_id']}/export?format=markdown"
    )
    assert exported_markdown.status_code == 200
    assert "## Validation plan" in exported_markdown.text
    assert "## Rollback considerations" in exported_markdown.text
    assert "No operational changes have been applied" in exported_markdown.text

    before = client.get(f"/investigations/{investigation_id}").json()
    reviewed = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={"expected_version": 1, "action": "approve", "reviewer": "Local reviewer"},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["package"]["review_status"] == "approved"
    assert reviewed.json()["message"] == (
        "Recommendation approved. No operational changes have been applied."
    )
    assert len(reviewed.json()["package"]["decision_history"]) == 1
    assert client.get(f"/investigations/{investigation_id}").json() == before
    duplicate = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={"expected_version": 1, "action": "approve"},
    )
    assert duplicate.status_code == 409
    stale = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={"expected_version": 2, "action": "approve"},
    )
    assert stale.status_code == 409

    events = client.get(f"/investigations/{investigation_id}/level2-events").json()
    assert [event["stage"] for event in events][-1] == "human_approved"
    assert events[-1]["actor"] == "human"
    trace = client.get(f"/investigations/{investigation_id}/trace").json()
    assert trace["level2_events"] == events
    assert events[-1]["stage"] in {"human_approved", "human_rejected", "revision_requested"}


def test_rejection_and_revision_preserve_history_and_require_feedback(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    report = client.post("/demos/schema").json()
    investigation_id = report["investigation_id"]
    package = client.post(f"/investigations/{investigation_id}/approval-packages").json()
    missing_feedback = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={"expected_version": 1, "action": "reject"},
    )
    assert missing_feedback.status_code == 409
    rejected = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={
            "expected_version": 1,
            "action": "reject",
            "reviewer": "Reviewer",
            "comments": "The proposed change needs narrower scope. Contact operator@example.com.",
        },
    )
    assert rejected.status_code == 200
    assert rejected.json()["package"]["review_status"] == "rejected"
    assert rejected.json()["package"]["decision_history"][0]["comments"]
    assert (
        "operator@example.com" not in rejected.json()["package"]["decision_history"][0]["comments"]
    )
    assert "No operational changes" in rejected.json()["message"]
    assert (
        client.get(f"/approval-packages/{package['package_id']}").json()
        == rejected.json()["package"]
    )

    second_investigation = client.post("/demos/schema").json()["investigation_id"]
    second = client.post(f"/investigations/{second_investigation}/approval-packages").json()
    revision = client.post(
        f"/approval-packages/{second['package_id']}/review",
        json={
            "expected_version": 1,
            "action": "request_revision",
            "reviewer": "Reviewer",
            "comments": "Please confirm the proposal remains supported by the report.",
        },
    )
    assert revision.status_code == 200
    new_package = revision.json()["package"]
    assert new_package["version"] == 2
    assert new_package["previous_package_id"] == second["package_id"]
    assert new_package["review_status"] == "pending_review"
    assert new_package["material_changes"]
    assert new_package["decision_history"][0]["action"] == "request_revision"
    versions = client.get(f"/approval-packages/{second['package_id']}/versions").json()
    assert [item["version"] for item in versions] == [1, 2]
    old = client.get(f"/approval-packages/{second['package_id']}").json()
    assert old["review_status"] == "revision_requested"


def test_legacy_report_survives_level2_schema_migration(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    report = client.post("/demos/schema").json()
    database = tmp_path / "approval.db"
    with sqlite3.connect(database) as db:
        db.execute("DROP TABLE level2_events")
        db.execute("DROP TABLE approval_decisions")
        db.execute("DROP TABLE approval_packages")
        db.execute("PRAGMA user_version=4")
    migrated = SQLiteStore(database)
    assert migrated.get_report(UUID(report["investigation_id"])) is not None
    assert migrated.list_approval_packages() == []
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == 6


def test_false_alarm_and_inconclusive_packages_cannot_be_approved(tmp_path: Path) -> None:
    client = client_for(tmp_path)
    false_alarm = client.post("/demos/false-alarm").json()
    false_plan = client.get(f"/investigations/{false_alarm['investigation_id']}/remediation").json()
    assert false_plan["eligibility"] == "no_action_required"
    assert false_plan["recommendation"] is None
    false_package = client.post(
        f"/investigations/{false_alarm['investigation_id']}/approval-packages"
    ).json()
    assert false_package["review_status"] == "no_action_required"
    blocked_false = client.post(
        f"/approval-packages/{false_package['package_id']}/review",
        json={"expected_version": 1, "action": "approve"},
    )
    assert blocked_false.status_code == 409

    inconclusive = client.post("/demos/insufficient").json()
    package = client.post(
        f"/investigations/{inconclusive['investigation_id']}/approval-packages"
    ).json()
    assert package["review_status"] == "insufficient_evidence"
    assert package["plan"]["recommendation"] is None
    blocked_inconclusive = client.post(
        f"/approval-packages/{package['package_id']}/review",
        json={"expected_version": 1, "action": "approve"},
    )
    assert blocked_inconclusive.status_code == 409
