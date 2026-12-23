"""Environment-backed settings with safe defaults for local foundation work."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, NonNegativeInt, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.workflow.state import InvestigationBudget


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="INCIDENT_INTELLIGENCE_",
        hide_input_in_errors=True,
        str_strip_whitespace=True,
        extra="ignore",
    )

    app_environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_path: Path = Path("data/incident-intelligence.db")
    investigation_max_iterations: PositiveInt = Field(default=12, le=100)
    investigation_max_tool_calls: PositiveInt = Field(default=40, le=1_000)
    investigation_max_model_calls: PositiveInt = Field(default=12, le=500)
    investigation_max_elapsed_seconds: PositiveInt = Field(default=900, le=86_400)
    investigation_max_token_usage: PositiveInt = Field(default=50_000, le=10_000_000)
    model_provider: str = Field(default="mock", min_length=1, max_length=128)
    model_identifier: str = Field(
        default="deterministic-foundation-fake", min_length=1, max_length=256
    )
    request_timeout_seconds: PositiveInt = Field(default=30, le=300)
    retry_limit: NonNegativeInt = Field(default=1, le=10)
    model_seed: int | None = None
    redaction_enabled: bool = True
    max_records: PositiveInt = Field(default=100, le=1000)
    max_response_bytes: PositiveInt = Field(default=262144, le=4194304)

    @property
    def investigation_budget(self) -> InvestigationBudget:
        return InvestigationBudget(
            max_iterations=self.investigation_max_iterations,
            max_tool_calls=self.investigation_max_tool_calls,
            max_model_calls=self.investigation_max_model_calls,
            max_elapsed_seconds=self.investigation_max_elapsed_seconds,
            max_token_usage=self.investigation_max_token_usage,
        )
