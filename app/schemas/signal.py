"""Validated abnormal-signal intake contract."""

from __future__ import annotations

from datetime import datetime
from typing import TypeAlias
from uuid import UUID, uuid4

from pydantic import Field, FiniteFloat, field_validator, model_validator

from app.schemas.base import StrictModel, require_aware_utc
from app.schemas.enums import Severity
from app.security.redaction import redact_text, sanitize_mapping

PrimitiveMetadata: TypeAlias = str | int | float | bool | None


class AbnormalSignal(StrictModel):
    """An observed anomaly; its existence does not imply a real incident."""

    signal_id: UUID = Field(default_factory=uuid4)
    source: str = Field(min_length=1, max_length=128)
    timestamp: datetime
    resource_id: str = Field(min_length=1, max_length=512)
    message: str = Field(min_length=1, max_length=20_000)
    severity_hint: Severity | None = None
    correlation_id: str | None = Field(default=None, max_length=256)
    observed_metrics: dict[str, FiniteFloat] = Field(default_factory=dict)
    correlation_ids: dict[str, str] = Field(default_factory=dict)
    source_metadata: dict[str, PrimitiveMetadata] = Field(default_factory=dict)

    @field_validator("observed_metrics")
    @classmethod
    def sanitize_metric_names(cls, value):
        return {redact_text(key): metric for key, metric in value.items()}

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return require_aware_utc(value)

    @field_validator("source_metadata", "correlation_ids")
    @classmethod
    def sanitize_metadata(cls, value):
        return sanitize_mapping(value)

    @field_validator("message", "source", "resource_id")
    @classmethod
    def sanitize_message(cls, value: str) -> str:
        return redact_text(value)

    @field_validator("correlation_id")
    @classmethod
    def sanitize_correlation(cls, value: str | None) -> str | None:
        return redact_text(value) if value else None

    @model_validator(mode="after")
    def promote_correlation_id(self):
        if self.correlation_id and "event" not in self.correlation_ids:
            self.correlation_ids = {**self.correlation_ids, "event": self.correlation_id}
        return self
