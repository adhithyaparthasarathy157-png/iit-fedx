"""Exercise the browser API against persisted synthetic investigations."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.evidence.store import SQLiteStore
from app.main import create_app


def console(tmp_path: Path) -> TestClient:
    return TestClient(create_app(Settings(_env_file=None, database_path=tmp_path / "console.db")))


def test_runtime_is_local_and_mode_is_explicit(tmp_path: Path) -> None:
    client = console(tmp_path)
    runtime = client.get("/runtime").json()
    assert runtime["ai_configured"] is False
    assert "transform" in runtime["resources"]
    assert len(runtime["demos"]) == 8
    assert client.post("/demos/schema?mode=ai_assisted").status_code == 409
    assert client.post("/demos/schema?mode=unknown").status_code == 422
    assert client.post("/demos/unknown").status_code == 422
    assert client.get("/investigations").json() == []


def test_runtime_marks_matching_remote_model_verified_from_recorded_response(
    tmp_path: Path,
) -> None:
    settings = Settings(
        _env_file=None,
        database_path=tmp_path / "runtime.db",
        reasoning_mode="ai_assisted",
        model_provider="openai_compatible",
        model_identifier="gemini-3.5-flash-lite",
        model_base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        model_api_key="synthetic-test-key",
    )
    store = SQLiteStore(settings.database_path)
    with store._connection() as db:
        db.execute("INSERT INTO investigations VALUES(?)", ("runtime-check",))
        payload = {
            "execution": {
                "usage": {"model_calls": 1, "token_usage": 15, "estimated_token_usage": 0},
                "reasoning_events": [
                    {
                        "provider": "openai_compatible",
                        "model_id": "gemini-3.5-flash-lite",
                        "status": "invalid",
                        "usage_measurement": "provider_reported",
                    }
                ],
            }
        }
        db.execute(
            "INSERT INTO reports VALUES(?, ?)",
            ("runtime-check", json.dumps(payload)),
        )

    runtime = TestClient(create_app(settings)).get("/runtime").json()

    assert runtime["model_identifier"] == "gemini-3.5-flash-lite"
    assert runtime["model_available"] is True
    assert runtime["connection_status"] == "response_received"
    assert runtime["model_calls"] == 1
    assert runtime["reported_tokens"] == 15


def test_masked_evidence_scoped_to_report_and_persisted(tmp_path: Path) -> None:
    client = console(tmp_path)
    response = client.post("/demos/permission")
    assert response.status_code == 201
    investigation = response.json()["investigation_id"]
    base = f"/investigations/{investigation}"
    client = console(tmp_path)
    assert client.get(base).json() == response.json()
    assert client.get("/investigations").json()[0]["investigation_id"] == investigation
    facts = client.get(base + "/evidence").json()
    fact = next(item for item in facts if item["source_type"] == "log")
    assert fact["redaction_applied"]
    detail = "/evidence/" + fact["evidence_id"]
    assert client.get(base + detail).json()["sanitized_content"] == fact["sanitized_content"]
    trace = client.get(base + "/trace")
    assert fact["tool_call_id"] in {call["tool_call_id"] for call in trace.json()["calls"]}
    for body in [response.text, str(fact), trace.text]:
        assert "synthetic-mask-check" not in body
    other = client.post("/demos/schema").json()["investigation_id"]
    assert client.get(f"/investigations/{other}{detail}").status_code == 404


def test_topology_and_simulated_history(tmp_path: Path) -> None:
    client = console(tmp_path)
    upstream = client.post("/demos/upstream").json()
    assert len(upstream["dependency_nodes"]) >= 2
    assert len(upstream["dependency_edges"]) >= 1
    simulated = client.post("/demos/schema?mode=simulated_ai").json()
    rows = client.get("/investigations").json()
    assert {row["investigation_id"]: row["mode"] for row in rows} == {
        upstream["investigation_id"]: "offline_deterministic",
        simulated["investigation_id"]: "simulated_ai",
    }


def test_cross_site_run_and_inappropriate_signal_input_are_rejected(tmp_path: Path) -> None:
    client = console(tmp_path)
    assert client.post("/demos/schema", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    for message in [
        "https://example.test",
        "SELECT 1",
        "curl example.test",
        "/etc/test",
        "password=example",
    ]:
        response = client.post(
            "/investigations",
            json={
                "source": "monitor",
                "resource_id": "tracking",
                "timestamp": "2026-05-04T08:04:00Z",
                "message": message,
            },
        )
        assert response.status_code == 422
        assert message not in response.text
    assert client.get("/investigations").json() == []


def test_private_local_model_setup_preserves_env_and_masked_input(tmp_path: Path) -> None:
    import importlib.util

    path = Path(__file__).resolve().parents[2] / "scripts" / "configure-local-model.py"
    spec = importlib.util.spec_from_file_location("private_setup", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(module)
    module._restrict_windows_acl = lambda _: None
    env = tmp_path / ".env"
    try:
        env.write_text("OTHER_SETTING=preserved\\nINCIDENT_INTELLIGENCE_MODEL_IDENTIFIER=old\\n")
        module.configure(env, ask=lambda _: "local-model", secret=lambda _: "synthetic-only-key")
        content = env.read_text()
        assert "OTHER_SETTING=preserved" in content
        assert "INCIDENT_INTELLIGENCE_MODEL_IDENTIFIER=local-model" in content
        assert "INCIDENT_INTELLIGENCE_MODEL_API_KEY=synthetic-only-key" in content
        assert content.count("INCIDENT_INTELLIGENCE_MODEL_API_KEY=") == 1
    finally:
        env.unlink(missing_ok=True)
