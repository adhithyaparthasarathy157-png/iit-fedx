"""Environment-backed settings with safe defaults for local foundation work."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import Field, NonNegativeInt, PositiveInt, SecretStr, model_validator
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
    source_catalog_path: Path = Path("evaluation/datasets/sample_platform")
    live_log_path: Path | None = None
    live_log_resource: str | None = Field(default=None, max_length=64)
    investigation_max_iterations: PositiveInt = Field(default=12, le=100)
    investigation_max_tool_calls: PositiveInt = Field(default=40, le=1_000)
    investigation_max_model_calls: PositiveInt = Field(default=12, le=500)
    investigation_max_elapsed_seconds: PositiveInt = Field(default=900, le=86_400)
    investigation_max_token_usage: PositiveInt = Field(default=50_000, le=10_000_000)
    reasoning_mode: Literal["offline_deterministic", "simulated_ai", "ai_assisted"] = (
        "offline_deterministic"
    )
    reasoning_fallback: Literal["stop", "deterministic"] = "stop"
    model_provider: Literal["mock", "openai_compatible"] = "mock"
    model_identifier: str = Field(default="", max_length=256)
    model_base_url: str = Field(default="https://api.openai.com/v1", max_length=2048)
    model_api_key: SecretStr | None = Field(default=None, repr=False)
    model_max_output_tokens: PositiveInt = Field(default=1200, le=8192)
    model_max_input_chars: PositiveInt = Field(default=16000, le=50000)
    model_response_mode: Literal["json_schema", "json_object"] = "json_schema"
    request_timeout_seconds: PositiveInt = Field(default=30, le=300)
    retry_limit: NonNegativeInt = Field(default=1, le=10)
    model_seed: int | None = None
    redaction_enabled: bool = True
    max_records: PositiveInt = Field(default=100, le=1000)
    max_response_bytes: PositiveInt = Field(default=262144, le=4194304)

    @model_validator(mode="after")
    def live_source_pair(self):
        if (self.live_log_path is None) != (self.live_log_resource is None):
            raise ValueError("live log path and resource must be configured together")
        if self.live_log_resource and not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_-]{0,63}", self.live_log_resource
        ):
            raise ValueError("invalid live log resource")
        return self

    @property
    def investigation_budget(self) -> InvestigationBudget:
        return InvestigationBudget(
            max_iterations=self.investigation_max_iterations,
            max_tool_calls=self.investigation_max_tool_calls,
            max_model_calls=self.investigation_max_model_calls,
            max_elapsed_seconds=self.investigation_max_elapsed_seconds,
            max_token_usage=self.investigation_max_token_usage,
        )
