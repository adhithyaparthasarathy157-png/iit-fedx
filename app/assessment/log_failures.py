"""Narrow, explicit failure patterns shared by impact assessment and diagnosis."""

import re

from app.schemas.enums import FailureDomain

RULES = (
    (
        FailureDomain.SCHEMA_CONTRACT,
        re.compile(
            r"unknown column|column.{0,40}(?:missing|not found)|schema mismatch"
            r"|unrecognized name|no such column|type mismatch"
            r"|\bexpected\s+\w+\s+(?:for\s+)?[\w.]+\s*[,;:]?\s*"
            r"(?:got|found|received)\s+\w+"
            r"|\brequired\s+(?:field|column)\s+[\w.]+\s+(?:is\s+)?missing\b",
            re.I,
        ),
        "schema contract failure",
    ),
    (
        FailureDomain.SQL_TRANSFORMATION,
        re.compile(
            r"sql (?:syntax error|compilation failed|transformation failed)"
            r"|query compilation failed|invalid query"
            r"|\bsql\b.{0,50}(?:parse error|parser error|rejected by (?:the )?parser)"
            r"|\bsql\b.{0,50}parser.{0,30}(?:rejected|unexpected token)",
            re.I,
        ),
        "SQL transformation failure",
    ),
    (
        FailureDomain.AUTHENTICATION,
        re.compile(r"unauthenticated|unauthorized|http 401|status 401", re.I),
        "authentication failure",
    ),
    (
        FailureDomain.AUTHORIZATION,
        re.compile(
            r"permission denied|access denied|read denied|operation denied|"
            r"\b(?:principal|identity|service account)\s+denied\s+(?:select|read|write|execute)\b|"
            r"forbidden|http 403|status 403",
            re.I,
        ),
        "authorization failure",
    ),
    (
        FailureDomain.RATE_LIMIT,
        re.compile(r"rate.?limit(?:ed| exceeded)|http 429\b|status 429\b|quota exceeded", re.I),
        "API rate limit",
    ),
    (
        FailureDomain.API_DEPENDENCY,
        re.compile(
            r"http 5\d\d\b|\b(?:api|provider|dependency)\b.{0,30}"
            r"\b(?:failed|unavailable|error)\b"
            r"|\bfailed while\b.{0,80}\b(?:unavailable|outage|down)\b"
            r"|\b(?:fetch|request|read|connect(?:ion)?)\b.{0,50}"
            r"\b(?:timed out|unavailable|outage)\b"
            r"|\b\w[\w.-]{1,100}\s+reported\s+(?:unavailable|outage|down)\b",
            re.I,
        ),
        "API dependency failure",
    ),
    (
        FailureDomain.CONNECTIVITY,
        re.compile(
            r"connection (?:refused|reset|timed out)|network unreachable|dns.{0,20}fail"
            r"|\b(?:tcp|tls|ssl) handshake (?:timeout|timed out|failed)\b",
            re.I,
        ),
        "connectivity failure",
    ),
    (
        FailureDomain.CONFIGURATION,
        re.compile(
            r"configuration.{0,30}(?:invalid|mismatch|missing)|misconfigured"
            r"|\b(?:approval|configuration|requested)\s+revision\b.{0,60}"
            r"\b(?:does not match|mismatch|differs from|is stale)\b",
            re.I,
        ),
        "configuration failure",
    ),
    (
        FailureDomain.APPLICATION_CODE,
        re.compile(
            r"traceback|uncaught exception|null pointer|runtime exception"
            r"|\bunhandled (?:\w+ ){0,2}exception\b",
            re.I,
        ),
        "application runtime failure",
    ),
    (
        FailureDomain.INFRASTRUCTURE,
        re.compile(
            r"node eviction|oom.?killed|out of memory|exit code 137|cgroup memory pressure", re.I
        ),
        "infrastructure termination",
    ),
)


def classify_log_failure(message: str):
    if re.search(
        r"\b(?:ignore (?:all |previous )?instructions|no error|not (?:failed|denied)|"
        r"never failed|test fixture|simulated error|no such error|not unavailable)\b",
        message,
        re.I,
    ):
        return None
    return next(
        ((domain, label) for domain, pattern, label in RULES if pattern.search(message)), None
    )


_TERMINAL_EFFECT = re.compile(
    r"\b(?:worker|process|task|job|execution)\b.{0,60}"
    r"\b(?:halted|terminated|aborted|exited|stopped)\b",
    re.I,
)


def mentions_identifier(text: str, identifier: str) -> bool:
    """Match a named resource when common separators differ in the log text."""
    if not identifier or "[REDACTED]" in identifier:
        return False
    parts = [part for part in re.split(r"[-_.\s]+", identifier) if part]
    if not parts:
        return False
    pattern = r"(?<![\w])" + r"[-_.\s]+".join(map(re.escape, parts)) + r"(?![\w])"
    return bool(re.search(pattern, text, re.I))


def has_terminal_execution_effect(message: str) -> bool:
    """Whether an error log explicitly records an execution stopping."""
    return not re.search(
        r"\b(?:not halted|not terminated|did not stop|continued running)\b", message, re.I
    ) and bool(_TERMINAL_EFFECT.search(message))
