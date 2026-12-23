from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.config.settings import Settings


def test_settings_load_environment_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INCIDENT_INTELLIGENCE_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("INCIDENT_INTELLIGENCE_INVESTIGATION_MAX_TOOL_CALLS", "7")

    settings = Settings(_env_file=None)

    assert settings.log_level == "DEBUG"
    assert settings.investigation_budget.max_tool_calls == 7
    assert settings.model_provider == "mock"


def test_settings_reject_invalid_budget() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, investigation_max_elapsed_seconds=0)


def test_invalid_environment_is_private(monkeypatch):
    monkeypatch.setenv("INCIDENT_INTELLIGENCE_LOG_LEVEL", "hidden")
    with pytest.raises(ValidationError) as caught:
        Settings(_env_file=None)
    assert "hidden" not in str(caught.value)
