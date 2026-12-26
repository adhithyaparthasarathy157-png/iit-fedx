"""Auditable records for completed runtime tool calls."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from uuid import UUID, uuid4

from pydantic import Field, JsonValue, NonNegativeInt, field_validator, model_validator

from app.evidence.models import EvidenceReference
from app.schemas.base import StrictModel, require_aware_utc
from app.schemas.enums import ToolExecutionStatus
from app.schemas.signal import PrimitiveMetadata
from app.security.redaction import redact_text, sanitize_mapping


def request_fingerprint(
    tool_id: str, operation: str, resource: str, parameters: dict[str, JsonValue]
) -> str:
    """Hash a canonical read identity without persisting selector values."""
    canonical = json.dumps(
        {
            "tool": tool_id,
            "operation": operation,
            "resource": resource,
            "parameters": parameters,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ToolCallRecord(StrictModel):
    request_id: UUID = Field(default_factory=uuid4)
    tool_version: str = "unknown"
    operation: str = "unknown"
    resource_id: str | None = None
    request_fingerprint: str | None = Field(
        default=None, min_length=64, max_length=64, pattern="^[a-f0-9]{64}$"
    )
    budget_consumed: int = Field(default=0, ge=0, le=1)
    invalid_records: NonNegativeInt = 0
    truncated: bool = False
    tool_call_id: UUID = Field(default_factory=uuid4)
    tool_name: str = Field(min_length=1, max_length=128)
    investigation_id: UUID
    sanitized_parameters: dict[str, PrimitiveMetadata] = Field(default_factory=dict)
    started_at: datetime
    ended_at: datetime
    execution_status: ToolExecutionStatus
    retrieved_evidence: list[EvidenceReference] = Field(default_factory=list)
    sanitized_error: str | None = Field(default=None, max_length=4_000)
    execution_duration_ms: NonNegativeInt

    @field_validator("started_at", "ended_at")
    @classmethod
    def normalize_timestamps(cls, value: datetime) -> datetime:
        return require_aware_utc(value)

    @field_validator("sanitized_error")
    @classmethod
    def sanitize_error(cls, value: str | None) -> str | None:
        return redact_text(value) if value is not None else None

    @model_validator(mode="after")
    def validate_duration(self) -> ToolCallRecord:
        duration_ms = round((self.ended_at - self.started_at).total_seconds() * 1_000)
        if self.retrieved_evidence and self.execution_status not in {
            ToolExecutionStatus.SUCCESS,
            ToolExecutionStatus.PARTIAL,
        }:
            raise ValueError("unsuccessful calls cannot return evidence")
        if self.ended_at < self.started_at:
            raise ValueError("ended_at must not precede started_at")
        if self.execution_duration_ms != duration_ms:
            raise ValueError("execution_duration_ms must match start and end timestamps")
        object.__setattr__(
            self, "sanitized_parameters", sanitize_mapping(self.sanitized_parameters)
        )
        return self
