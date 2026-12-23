"""Small, explicit redaction helpers for storage and structured logging.

These are defense-in-depth controls, not a complete data-loss-prevention system.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"

_KEYS = (
    r"api[-_]?key|authorization|credentials?|password|passwd|secret|session|token|"
    r"private[-_]?key|access[-_]?key|connection[-_]?string|client[-_]?email|phone|email|"
    r"mobile|pwd|dsn|customer[-_]?id"
)
SENSITIVE_KEY_PATTERN = re.compile(_KEYS, re.I)
_PRIVATE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S
)
_HEADER = re.compile(r"(?im)(\bauthorization[ \t]*:[ \t]*)[^\r\n]+")
_AUTH = re.compile(r"(?i)\b(?:bearer|basic)\s+[^\s,;\"']+")
_ASSIGN = re.compile(
    rf"""(?i)(?<![\w-])(["']?[\w-]{{0,64}}(?:{_KEYS})[\w-]*["']?\s*[:=]\s*)"""
    r"""(?:"[^"]*"|'[^']*'|\[REDACTED\](?="[,}])|[^\s,;&]+)"""
)
_URI = re.compile(r"(?i)\b[a-z][\w+.-]*://[^\s/]+@[^\s]+")
_PERSONAL = re.compile(
    r"(?<![\w-])\+\d{1,3}[ .-]\d{3,5}[ .-]\d{5,7}(?!\d)|"
    r"[\w.+-]{1,128}@[\w.-]+\.\w+|\bsk-[\w-]{16,}|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b|"
    r"(?<![\w-])(?:\+?\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3}[ .-]?\d{4}(?![\w-])"
)


def redact_text(value: str) -> str:
    value = _HEADER.sub(lambda m: m[1] + REDACTED, value)
    for pattern in (_PRIVATE, _URI, _AUTH, _PERSONAL):
        value = pattern.sub(REDACTED, value)

    def mask(match):
        # Preserve the JSON delimiters around an already sanitized field.
        if match[0] == match[1] + '"' + REDACTED + '"':
            return match[0]
        return match[1] + REDACTED

    return _ASSIGN.sub(mask, value)


def sanitize_value(item: Any) -> Any:
    if isinstance(item, Mapping):
        return sanitize_mapping(item)
    if isinstance(item, (list, tuple)):
        return [sanitize_value(x) for x in item]
    return redact_text(item) if isinstance(item, str) else item


def sanitize_mapping(value: Mapping[str, Any]) -> dict[str, Any]:
    return {
        redact_text(k): REDACTED if SENSITIVE_KEY_PATTERN.search(k) else sanitize_value(v)
        for k, v in value.items()
    }
