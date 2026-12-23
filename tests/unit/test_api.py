from __future__ import annotations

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
