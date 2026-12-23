from collections.abc import Callable
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, Field, JsonValue, StrictInt

from app.evidence.models import EvidenceReference
from app.schemas.base import StrictModel
from app.schemas.enums import EvidenceSourceType, ToolExecutionStatus
from app.tools.policy import ReadOnlyToolPolicy, ToolCapability, ToolDeclaration

OPERATIONS = {
    "logs": (ToolCapability.READ_LOGS, EvidenceSourceType.LOG),
    "metrics": (ToolCapability.READ_METRICS, EvidenceSourceType.METRIC),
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


class ReadParams(StrictModel, frozen=True):
    limit: StrictInt = Field(default=100, ge=1, le=1000)


class Observation(StrictModel, frozen=True):
    event_id: UUID
    timestamp: AwareDatetime | None = None
    locator: str = Field(min_length=1, max_length=2000)
    content: str = Field(min_length=1, max_length=100000, repr=False)
    metadata: dict[str, JsonValue] = Field(default_factory=dict, repr=False)


class Batch(StrictModel):
    records: list[Observation]
    partial: bool = False
    truncated: bool = False


class Definition(ToolDeclaration, frozen=True):
    tool_name: Slug
    version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    operation: Literal["logs", "metrics", "schema"]
    capabilities: frozenset[ToolCapability] = Field(min_length=1)
    allowed_resource_patterns: tuple[Slug, ...] = Field(min_length=1)
    read_only: Literal[True] = True
    timeout: float = Field(gt=0, le=300, strict=True)
    input_schema: type[ReadParams] = ReadParams
    output_schema: type[Batch] = Batch


def authorize(spec: Definition) -> None:
    ReadOnlyToolPolicy.validate(spec)
    if spec.capabilities != {OPERATIONS[spec.operation][0]} or spec.read_only is not True:
        raise ValueError("operation capability mismatch")


Reader = Callable[[str, ReadParams], bytes]


class Registry:
    """Trusted startup builder. Gateways take a private snapshot."""

    def __init__(self):
        self._entries: dict[str, tuple[Definition, Reader]] = {}

    def register(self, spec: Definition, reader: Reader) -> None:
        if not isinstance(spec, Definition) or not callable(reader):
            raise ValueError("invalid registration")
        spec = Definition.model_validate(spec.model_dump())
        authorize(spec)
        if spec.tool_name in self._entries:
            raise ValueError("duplicate tool")
        self._entries[spec.tool_name] = (spec, reader)

    def snapshot(self):
        return self._entries.copy()
