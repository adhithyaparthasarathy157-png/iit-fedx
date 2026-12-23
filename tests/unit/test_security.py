from __future__ import annotations

import pytest

from app.security.redaction import REDACTED, redact_text, sanitize_mapping
from app.tools.policy import (
    ReadOnlyToolPolicy,
    ToolCapability,
    ToolCapabilityError,
    ToolDeclaration,
)


def test_redaction_masks_common_secret_shapes() -> None:
    sanitized = redact_text("Authorization: Bearer synthetic-secret token=synthetic-token")

    assert "synthetic-secret" not in sanitized
    assert "synthetic-token" not in sanitized
    assert REDACTED in sanitized


def test_mapping_sanitization_redacts_sensitive_keys_recursively() -> None:
    sanitized = sanitize_mapping({"api_key": "not-for-logs", "nested": {"password": "also-hidden"}})

    assert sanitized == {"api_key": REDACTED, "nested": {"password": REDACTED}}


def test_read_only_policy_accepts_declared_read_access() -> None:
    declaration = ToolDeclaration(
        tool_name="read_logs",
        description="Reads logs from an approved source.",
        capabilities={ToolCapability.READ_LOGS},
        allowed_resource_patterns=("projects/*/logs/*",),
    )

    assert ReadOnlyToolPolicy.validate(declaration) == declaration


@pytest.mark.parametrize(
    "capability",
    [ToolCapability.MODIFY_RESOURCE, ToolCapability.EXECUTE_SHELL, ToolCapability.WRITE_CLOUD],
)
def test_read_only_policy_rejects_mutation_and_execution(capability: ToolCapability) -> None:
    declaration = ToolDeclaration(
        tool_name="unsafe",
        description="Unsafe capability for test coverage.",
        capabilities={capability},
    )

    with pytest.raises(ToolCapabilityError):
        ReadOnlyToolPolicy.validate(declaration)
