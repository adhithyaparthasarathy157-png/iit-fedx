from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.main import APP_VERSION, create_app


def test_health_endpoint_is_available_without_exposing_configuration() -> None:
    app = create_app(Settings(_env_file=None, app_environment="test"))
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": APP_VERSION}
    assert "database_path" not in response.text


def test_investigation_api_runs_workflow_and_exposes_scoped_views(tmp_path) -> None:
    sample_catalog = (
        Path(__file__).resolve().parents[2] / "evaluation" / "datasets" / "sample_platform"
    )
    app = create_app(
        Settings(
            _env_file=None,
            app_environment="test",
            database_path=tmp_path / "api.db",
            source_catalog_path=sample_catalog,
        )
    )
    client = TestClient(app)
    signal = {
        "source": "synthetic-monitor",
        "resource_id": "tracking",
        "timestamp": "2026-05-04T08:04:00Z",
        "message": "Synthetic HTTP error alert",
    }

    created = client.post("/investigations", json=signal)

    assert created.status_code == 201
    report = created.json()
    investigation_id = report["investigation_id"]
    assert report["original_signal"]["message"] == signal["message"]
    assert report["execution"]["reasoning_mode"] == "offline_deterministic"
    assert client.get(f"/investigations/{investigation_id}").json() == report
    evidence = client.get(f"/investigations/{investigation_id}/evidence")
    assert evidence.status_code == 200 and evidence.json()
    assert all("sanitized_content" in item for item in evidence.json())
    assert "sample-mask-me" not in evidence.text
    assert client.get(f"/investigations/{investigation_id}/timeline").json()
    trace = client.get(f"/investigations/{investigation_id}/trace")
    assert trace.status_code == 200
    assert trace.json()["execution"]["investigation_id"] == investigation_id
    assert client.get("/health").status_code == 200
    restarted = create_app(
        Settings(
            _env_file=None,
            app_environment="test",
            database_path=tmp_path / "api.db",
            source_catalog_path=sample_catalog,
        )
    )
    assert TestClient(restarted).get(f"/investigations/{investigation_id}").json() == report


def test_investigation_api_does_not_accept_out_of_scope_resources(tmp_path) -> None:
    app = create_app(
        Settings(_env_file=None, app_environment="test", database_path=tmp_path / "scope.db")
    )
    client = TestClient(app)
    response = client.post(
        "/investigations",
        json={
            "source": "synthetic-monitor",
            "resource_id": "unregistered-resource",
            "timestamp": "2026-05-04T08:04:00Z",
            "message": "Synthetic alert",
        },
    )
    assert response.status_code == 422


def test_api_rejects_request_configuration_without_echoing_values(tmp_path):
    client = TestClient(create_app(Settings(_env_file=None, database_path=tmp_path / "review.db")))
    response = client.post(
        "/investigations",
        json={
            "source": "test",
            "resource_id": "tracking",
            "timestamp": "2026-05-04T08:04:00Z",
            "message": "anomaly",
            "source_catalog_path": "private_fixture",
        },
    )
    assert response.status_code == 422
    assert "private_fixture" not in response.text
    for suffix in ("", "/trace", "/timeline", "/evidence"):
        assert (
            client.get("/investigations/00000000-0000-0000-0000-000000000000" + suffix).status_code
            == 404
        )
