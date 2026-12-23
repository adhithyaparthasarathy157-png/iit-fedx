"""Timestamped events reconstructed from referenced evidence."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from pydantic import Field, field_validator

from app.evidence.models import EvidenceReference
from app.schemas.base import StrictModel, require_aware_utc
from app.schemas.enums import TimestampPrecision


class TimelineEvent(StrictModel):
    event_id: UUID = Field(default_factory=uuid4)
    timestamp: datetime
    resource_id: str | None = Field(default=None, max_length=512)
    description: str = Field(min_length=1, max_length=5_000)
    evidence_references: list[EvidenceReference] = Field(default_factory=list)
    timestamp_precision: TimestampPrecision = TimestampPrecision.UNKNOWN
    timestamp_uncertainty_note: str | None = Field(default=None, max_length=1_000)

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return require_aware_utc(value)
