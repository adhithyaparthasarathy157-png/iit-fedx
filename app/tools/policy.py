"""Capability gate for the runtime investigation agent.

This policy applies to the finished investigation runtime, not to developer tools
used to build this repository.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import Field

from app.schemas.base import StrictModel


class ToolCapability(StrEnum):
    READ_LOGS = "read_logs"
    READ_METRICS = "read_metrics"
    READ_TRACES = "read_traces"
    READ_TICKETS = "read_tickets"
    READ_SOURCE = "read_source"
    READ_METADATA = "read_metadata"
    MODIFY_RESOURCE = "modify_resource"
    WRITE_DATABASE = "write_database"
    WRITE_FILESYSTEM = "write_filesystem"
    WRITE_CLOUD = "write_cloud"
    EXECUTE_SHELL = "execute_shell"
    EXECUTE_PYTHON = "execute_python"
    UNRESTRICTED_NETWORK = "unrestricted_network"


class ToolDeclaration(StrictModel):
    tool_name: str = Field(min_length=1, max_length=128)
    description: str = Field(min_length=1, max_length=1_000)
    capabilities: set[ToolCapability] = Field(min_length=1)
    allowed_resource_patterns: tuple[str, ...] = ()


class ToolCapabilityError(ValueError):
    """Raised before a non-read-only tool reaches an investigation workflow."""


class ReadOnlyToolPolicy:
    allowed_capabilities = frozenset(
        {
            ToolCapability.READ_LOGS,
            ToolCapability.READ_METRICS,
            ToolCapability.READ_TRACES,
            ToolCapability.READ_TICKETS,
            ToolCapability.READ_SOURCE,
            ToolCapability.READ_METADATA,
        }
    )

    @classmethod
    def validate(cls, declaration: ToolDeclaration) -> ToolDeclaration:
        forbidden = declaration.capabilities - cls.allowed_capabilities
        if forbidden:
            values = ", ".join(sorted(capability.value for capability in forbidden))
            raise ToolCapabilityError(f"tool {declaration.tool_name!r} is not read-only: {values}")
        return declaration
