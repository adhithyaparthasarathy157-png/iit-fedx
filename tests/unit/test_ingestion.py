import json
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.ingestion import UploadRequest, normalize_upload
from app.main import create_app


def signal(resource="new-payment-worker"):
    return {
        "source": "external-monitor",
        "resource_id": resource,
        "timestamp": "2026-05-04T08:04:00Z",
        "message": "Elevated failures reported by the service monitor",
        "severity_hint": "high",
        "correlation_id": "run-19",
    }


def test_jsonl_aliases_and_manual_resource_mapping_are_normalized_and_sanitized():
    parsed = UploadRequest.model_validate(
        {
            "signal": signal(),
            "files": [
                {
                    "filename": "../../private-log.jsonl",
                    "category": "application_logs",
                    "field_mapping": {"resource": "__signal_resource__"},
                    "content": (
                        '{"event_time":"2026-05-04T08:03:00Z",'
                        '"description":"request failed", "api_key":"synthetic-secret",'
                        '"correlation_id":"synthetic-correlation"}\n'
                        "{malformed\n"
                    ),
                }
            ],
        }
    )

    result = normalize_upload(parsed)

    assert result.summary.accepted_records == 1
    assert result.summary.rejected_records == 1
    observation = result.records["logs"]["new-payment-worker"][0]
    assert observation.locator == "upload:private-log.jsonl#record=1"
    assert observation.timestamp == datetime(2026, 5, 4, 8, 3, tzinfo=UTC)
    assert json.loads(observation.content)["correlations"] == {"event": "synthetic-correlation"}
    assert "synthetic-secret" not in observation.content
    assert "request failed" in observation.content


def test_ambiguous_upload_requires_category_and_rejects_unsafe_formats():
    request = UploadRequest.model_validate(
        {
            "signal": signal(),
            "files": [
                {"filename": "data.json", "content": '[{"resource":"x","mystery":1}]'},
                {"filename": "script.py", "content": "print('no')"},
            ],
        }
    )

    result = normalize_upload(request)

    assert result.summary.usable is False
    assert result.summary.files[0].category is None
    assert result.summary.files[0].rejected_records == 1
    assert "choose JSON" in result.summary.files[1].messages[0]


def test_upload_limits_are_enforced_without_echoing_content():
    try:
        UploadRequest.model_validate(
            {
                "signal": signal(),
                "files": [
                    {
                        "filename": "large.log",
                        "category": "application_logs",
                        "content": "x" * 600_000,
                    }
                ],
            }
        )
    except ValueError as error:
        assert "600000" not in str(error)
    else:
        raise AssertionError("oversized request must be rejected")


def test_upload_investigation_isolated_from_other_uploads_and_duplicate_alerts(tmp_path):
    app = create_app(
        Settings(_env_file=None, app_environment="test", database_path=tmp_path / "upload.db")
    )
    client = TestClient(app)
    first = {
        "signal": signal("fresh-worker-alpha"),
        "files": [
            {
                "filename": "fresh.jsonl",
                "category": "application_logs",
                "field_mapping": {"resource": "__signal_resource__"},
                "content": (
                    '{"timestamp":"2026-05-04T08:03:00Z", "message":"worker alpha request failure",'
                    '"severity":"ERROR"}\n'
                ),
            }
        ],
    }
    second = {
        "signal": signal("fresh-worker-beta"),
        "files": [
            {
                "filename": "fresh.jsonl",
                "category": "application_logs",
                "field_mapping": {"resource": "__signal_resource__"},
                "content": (
                    '{"timestamp":"2026-05-04T08:03:00Z", "message":"worker beta unrelated record",'
                    '"severity":"INFO"}\n'
                ),
            }
        ],
    }

    preview = client.post("/investigations/upload/preview", json=first)
    created = client.post("/investigations/upload", json=first)
    duplicate = client.post("/investigations/upload", json=first)
    other = client.post("/investigations/upload", json=second)
    revised = {
        **first,
        "files": [
            {
                **first["files"][0],
                "content": (
                    '{"timestamp":"2026-05-04T08:03:00Z",'
                    '"message":"worker alpha additional failure","severity":"ERROR"}\n'
                ),
            }
        ],
    }
    updated_evidence = client.post("/investigations/upload", json=revised)

    assert preview.status_code == 200
    assert preview.json()["accepted_records"] == 1
    assert created.status_code == 201
    assert created.json()["ingestion"]["accepted_records"] == 1
    assert duplicate.status_code == 200
    assert (
        duplicate.json()["report"]["investigation_id"]
        == created.json()["report"]["investigation_id"]
    )
    assert other.status_code == 201
    assert updated_evidence.status_code == 201
    assert (
        updated_evidence.json()["report"]["investigation_id"]
        != created.json()["report"]["investigation_id"]
    )
    first_id = created.json()["report"]["investigation_id"]
    evidence = client.get(f"/investigations/{first_id}/evidence").text
    assert "worker alpha" in evidence
    assert "worker beta" not in evidence


def test_live_connector_is_unconfigured_by_default_and_reads_only_configured_file(tmp_path):
    source = tmp_path / "live.jsonl"
    observed_at = datetime.now(UTC).isoformat()
    source.write_text(
        f'{{"timestamp":"{observed_at}","message":"request failed", "severity":"ERROR"}}\n',
        encoding="utf-8",
    )
    client = TestClient(
        create_app(
            Settings(
                _env_file=None,
                app_environment="test",
                database_path=tmp_path / "live.db",
                live_log_path=source,
                live_log_resource="fresh-live-worker",
            )
        )
    )

    status = client.get("/live/status")
    events = client.get("/live/observations")
    started = client.post(
        "/live/investigations",
        json={**signal("fresh-live-worker"), "timestamp": datetime.now(UTC).isoformat()},
    )
    replay = client.get(f"/investigations/{started.json()['investigation_id']}/evidence")

    assert status.status_code == 200
    assert status.json()["configured"] is True
    assert events.status_code == 200
    assert events.json()["observations"][0]["message"] == "request failed"
    assert started.status_code == 201
    assert "live_monitored_file" in replay.text
    assert "live.jsonl" in replay.text
    assert "record_reference" in replay.text


def test_live_connector_rejects_unavailable_configured_path(tmp_path):
    client = TestClient(
        create_app(
            Settings(
                _env_file=None,
                app_environment="test",
                database_path=tmp_path / "missing.db",
                live_log_path=tmp_path / "missing.jsonl",
                live_log_resource="fresh-live-worker",
            )
        )
    )

    assert client.get("/live/status").json()["status"] == "source_unavailable"
