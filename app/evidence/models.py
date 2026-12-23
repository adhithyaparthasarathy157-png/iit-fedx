"""Traceable, immutable evidence records generated at a retrieval boundary."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from types import MappingProxyType
from uuid import UUID, uuid4

from pydantic import (
    ConfigDict,
    Field,
    JsonValue,
    field_serializer,
    field_validator,
    model_validator,
)

from app.schemas.base import StrictModel, require_aware_utc
from app.schemas.enums import EvidenceSourceType
from app.security.redaction import redact_text, sanitize_mapping, sanitize_value


def freeze(value):
    if isinstance(value, dict):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(map(freeze, value))
    return value


class RedactionMetadata(StrictModel, frozen=True):
    applied: bool = False
    policy_version: str = Field(default="gateway-v2", min_length=1, max_length=64)
    redacted_fields: tuple[str, ...] = ()


class EvidenceReference(StrictModel, frozen=True):
    evidence_id: UUID
    relevance_note: str | None = Field(default=None, max_length=1_000)


class EvidenceRecord(StrictModel):
    """Immutable sanitized evidence created by trusted retrieval code, never an LLM."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, frozen=True)

    tool_call_id: UUID | None = None
    tool_version: str = "unknown"
    event_id: UUID | None = None
    evidence_id: UUID
    investigation_id: UUID
    source_type: EvidenceSourceType
    source_locator: str = Field(min_length=1, max_length=2_000)
    resource_id: str | None = Field(default=None, max_length=512)
    event_timestamp: datetime | None = None
    retrieved_at: datetime
    sanitized_content: str = Field(min_length=1, max_length=100_000)
    retrieval_tool: str = Field(min_length=1, max_length=128)
    provenance_metadata: dict[str, JsonValue] = Field(default_factory=dict, validate_default=True)
    content_integrity_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    redaction: RedactionMetadata = Field(default_factory=RedactionMetadata)

    @field_validator("provenance_metadata")
    @classmethod
    def immutable(cls, value):
        return freeze(value)

    @field_serializer("provenance_metadata")
    def serialize_metadata(self, value):
        return sanitize_value(value)

    @field_validator("event_timestamp", "retrieved_at")
    @classmethod
    def normalize_timestamps(cls, value: datetime | None) -> datetime | None:
        return require_aware_utc(value) if value is not None else None

    @model_validator(mode="after")
    def validate_integrity_hash(self) -> EvidenceRecord:
        expected = self.hash_content(self.sanitized_content)
        if self.content_integrity_hash != expected:
            raise ValueError("content_integrity_hash must match sanitized_content")
        return self

    @staticmethod
    def hash_content(content: str) -> str:
        return hashlib.sha256(content.encode("utf-8")).hexdigest()

    @property
    def deduplication_key(self) -> str:
        """Stable key for future immutable local storage and retrieval deduplication."""
        identity = [
            self.source_type,
            self.source_locator,
            self.resource_id,
            str(self.event_id or self.evidence_id),
            str(self.event_timestamp),
            self.content_integrity_hash,
        ]
        return f"{self.investigation_id}:" + self.hash_content(json.dumps(identity))

    @classmethod
    def from_retrieval(
        cls,
        *,
        investigation_id: UUID,
        source_type: EvidenceSourceType,
        source_locator: str,
        raw_content: str,
        tool_call_id: UUID | None = None,
        tool_version: str = "unknown",
        event_id: UUID | None = None,
        retrieval_tool: str,
        resource_id: str | None = None,
        event_timestamp: datetime | None = None,
        retrieved_at: datetime | None = None,
        provenance_metadata: dict[str, JsonValue] | None = None,
        redacted_fields: list[str] | None = None,
    ) -> EvidenceRecord:
        """Mint evidence identity in trusted retrieval code after sanitization."""
        sanitized_content = redact_text(raw_content).strip()
        # Mask values inside structured exports without consuming JSON delimiters.
        if raw_content.startswith("{") and source_locator.startswith("offline:"):
            payload = json.loads(raw_content)
            if not isinstance(payload, dict):
                raise ValueError("invalid normalized observation")
            sanitized_content = json.dumps(
                sanitize_mapping(payload),
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
        metadata = sanitize_mapping(provenance_metadata or {})
        locator = redact_text(source_locator)
        resource = redact_text(resource_id) if resource_id else None
        fields = list(redacted_fields or [])
        if metadata != (provenance_metadata or {}):
            fields.append("metadata")
        if locator != source_locator or resource != resource_id:
            fields.append("source")
        if sanitized_content != raw_content.strip():
            fields.append("content")
        return cls(
            evidence_id=uuid4(),
            investigation_id=investigation_id,
            source_type=source_type,
            source_locator=locator,
            resource_id=resource,
            tool_call_id=tool_call_id,
            tool_version=tool_version,
            event_id=event_id,
            event_timestamp=event_timestamp,
            retrieved_at=retrieved_at or datetime.now(UTC),
            sanitized_content=sanitized_content,
            retrieval_tool=retrieval_tool,
            provenance_metadata=metadata,
            content_integrity_hash=cls.hash_content(sanitized_content),
            redaction=RedactionMetadata(
                applied=bool(fields),
                redacted_fields=fields,
            ),
        )
