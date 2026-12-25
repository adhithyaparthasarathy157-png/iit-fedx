import json
import sqlite3

from fastapi.testclient import TestClient

from app.adapters.catalog import Catalog
from app.config import Settings
from app.main import create_app
from examples.controlled_ops_demo import prepare


def test_controlled_ops_producer_records_observed_schema_and_correlated_runs(tmp_path):
    root = tmp_path / "producer"
    database, catalog_root, failure_time, job_id = prepare(root)

    catalog = Catalog.load(catalog_root)
    assert {source.category for source in catalog.sources} == {"logs", "schema"}
    snapshots = json.loads((catalog_root / "schema.json").read_text())["snapshots"]
    logs = [json.loads(line) for line in (catalog_root / "logs.jsonl").read_text().splitlines()]
    assert len(snapshots) == 2
    assert len(logs) == 2
    assert all(item["correlations"]["job"] == job_id for item in [*snapshots, *logs])
    assert snapshots[0]["columns"][-1]["name"] == "zone"
    assert snapshots[1]["columns"][-1]["name"] == "region"
    failure = next(item for item in logs if item["severity"] == "ERROR")
    assert failure["timestamp"] == failure_time
    assert "no such column: zone" in failure["message"]

    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(shipments)")}
    assert "region" in columns and "zone" not in columns


def test_controlled_ops_catalog_proves_cause_through_investigation_api(tmp_path):
    _, catalog_root, failure_time, job_id = prepare(tmp_path / "producer")
    settings = Settings(
        _env_file=None,
        database_path=tmp_path / "nexus-review.sqlite",
        source_catalog_path=catalog_root,
        reasoning_mode="offline_deterministic",
        model_provider="mock",
    )
    client = TestClient(create_app(settings))
    response = client.post(
        "/investigations?mode=offline_deterministic",
        json={
            "source": "shipment-processor-monitor",
            "resource_id": "shipment-processor",
            "timestamp": failure_time,
            "message": "Shipment transformation exceeded its expected run outcome",
            "severity_hint": "high",
            "correlation_id": job_id,
        },
    )

    assert response.status_code == 201, response.text
    report = response.json()
    assert report["incident_status"] == "confirmed"
    assert report["diagnosis"]["verification_status"] == "verified"
    assert "Column zone was removed" in report["diagnosis"]["root_cause_description"]
    assert report["usage_summary"]["model_calls"] == 0
    assert report["usage_summary"]["tool_calls"] > 0
