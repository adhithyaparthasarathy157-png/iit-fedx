from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, Field, JsonValue, StrictInt, field_validator

from app.evidence.models import EvidenceReference
from app.schemas.base import StrictModel
from app.schemas.enums import EvidenceSourceType, ToolExecutionStatus
from app.tools.policy import ReadOnlyToolPolicy, ToolCapability, ToolDeclaration

OPERATIONS = {
    "logs": (ToolCapability.READ_LOGS, EvidenceSourceType.LOG),
    "metrics": (ToolCapability.READ_METRICS, EvidenceSourceType.METRIC),
    "pipelines": (ToolCapability.READ_METADATA, EvidenceSourceType.PIPELINE),
    "repository": (ToolCapability.READ_SOURCE, EvidenceSourceType.SOURCE_CODE),
    "configuration": (ToolCapability.READ_METADATA, EvidenceSourceType.CONFIGURATION),
    "dependencies": (ToolCapability.READ_METADATA, EvidenceSourceType.DEPENDENCY),
    "cloud": (ToolCapability.READ_METADATA, EvidenceSourceType.CLOUD_AUDIT),
    "quality": (ToolCapability.READ_METADATA, EvidenceSourceType.DATA_QUALITY),
    "incidents": (ToolCapability.READ_TICKETS, EvidenceSourceType.TICKET),
    "schema": (ToolCapability.READ_METADATA, EvidenceSourceType.SCHEMA),
}
Slug = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")]


class ToolRequest(StrictModel, frozen=True):
    request_id: UUID = Field(default_factory=uuid4)
    investigation_id: UUID
    tool_id: str = Field(min_length=1, max_length=128)
    operation: str = Field(min_length=1, max_length=128)
    resource: str = Field(min_length=1, max_length=512)
    parameters: dict[str, JsonValue] = Field(default_factory=dict, repr=False)


class ToolResult(StrictModel):
    request_id: UUID
    investigation_id: UUID
    tool_id: str
    tool_call_id: UUID
    status: ToolExecutionStatus
    evidence: list[EvidenceReference]
    error: str | None
    duration_ms: int
    retrieved_at: AwareDatetime
    partial: bool
    truncated: bool
    remaining_calls: int
    remaining_seconds: float
    invalid_records: int = 0
    next_offset: int | None = None


class ReadParams(StrictModel, frozen=True):
    limit: StrictInt = Field(default=100, ge=1, le=1000)


class PagedParams(ReadParams):
    offset: StrictInt = Field(default=0, ge=0, le=10000)


class Observation(StrictModel, frozen=True):
    event_id: UUID
    timestamp: AwareDatetime | None = None
    locator: str = Field(min_length=1, max_length=2000)
    content: str = Field(min_length=1, max_length=100000, repr=False)
    metadata: dict[str, JsonValue] = Field(default_factory=dict, repr=False)


class Batch(StrictModel):
    invalid_records: StrictInt = Field(default=0, ge=0)
    records: list[Observation]
    partial: bool = False
    truncated: bool = False


class Definition(ToolDeclaration, frozen=True):
    tool_name: Slug
    version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    operation: Slug
    capabilities: frozenset[ToolCapability] = Field(min_length=1)
    allowed_resource_patterns: tuple[Slug, ...] = Field(min_length=1)
    read_only: Literal[True] = True
    timeout: float = Field(gt=0, le=300, strict=True)
    input_schema: type[ReadParams] = ReadParams
    output_schema: type[Batch] = Batch

    @field_validator("operation")
    @classmethod
    def known_operation(cls, value):
        if value not in OPERATIONS:
            raise ValueError("unknown operation")
        return value


def authorize(spec: Definition) -> None:
    ReadOnlyToolPolicy.validate(spec)
    if (
        spec.operation not in OPERATIONS
        or spec.capabilities != {OPERATIONS[spec.operation][0]}
        or spec.read_only is not True
    ):
        raise ValueError("operation capability mismatch")


@dataclass(frozen=True)
class ReadContext:
    resources: frozenset[str]
    expired: Callable[[], bool]
    max_bytes: int


class SourceError(Exception):
    def __init__(
        self,
        code: Literal[
            "source_unavailable", "invalid_dataset", "dataset_too_large", "response_too_large"
        ],
    ):
        self.code = code


@dataclass(frozen=True)
class ScopedReader:
    read: Callable[[str, PagedParams, ReadContext], bytes]


Reader = Callable[[str, ReadParams], bytes] | ScopedReader


class Registry:
    """Trusted startup builder. Gateways take a private snapshot."""

    def __init__(self):
        self._entries: dict[str, tuple[Definition, Reader]] = {}

    def register(self, spec: Definition, reader: Reader) -> None:
        if not isinstance(spec, Definition) or not (
            callable(reader) or isinstance(reader, ScopedReader)
        ):
            raise ValueError("invalid registration")
        spec = Definition.model_validate(spec.model_dump())
        if isinstance(reader, ScopedReader) and (
            not callable(reader.read) or not issubclass(spec.input_schema, PagedParams)
        ):
            raise ValueError("invalid scoped reader")
        authorize(spec)
        if spec.tool_name in self._entries:
            raise ValueError("duplicate tool")
        self._entries[spec.tool_name] = (spec, reader)

    def snapshot(self):
        return self._entries.copy()
