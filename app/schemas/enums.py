"""Stable vocabulary for Level 1 investigation contracts."""

from enum import StrEnum


class IncidentStatus(StrEnum):
    UNKNOWN = "unknown"
    CONFIRMED = "confirmed"
    FALSE_ALARM = "false_alarm"
    INCONCLUSIVE = "inconclusive"


class Severity(StrEnum):
    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FailureDomain(StrEnum):
    DATA_PIPELINE = "data_pipeline"
    SCHEMA_CONTRACT = "schema_contract"
    SQL_TRANSFORMATION = "sql_transformation"
    CLOUD_SERVICE = "cloud_service"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    CONNECTIVITY = "connectivity"
    INFRASTRUCTURE = "infrastructure"
    CONFIGURATION = "configuration"
    API_DEPENDENCY = "api_dependency"
    RATE_LIMIT = "rate_limit"
    DATA_QUALITY = "data_quality"
    APPLICATION_CODE = "application_code"
    OTHER = "other"
    UNKNOWN = "unknown"


class EvidenceSourceType(StrEnum):
    SCHEMA = "schema"
    LOG = "log"
    METRIC = "metric"
    TRACE = "trace"
    TICKET = "ticket"
    SOURCE_CODE = "source_code"
    CONFIGURATION = "configuration"
    DATABASE = "database"
    PIPELINE = "pipeline"
    DEPENDENCY = "dependency"
    DATA_QUALITY = "data_quality"
    CLOUD_AUDIT = "cloud_audit"
    OTHER = "other"


class HypothesisStatus(StrEnum):
    UNTESTED = "untested"
    INVESTIGATING = "investigating"
    SUPPORTED = "supported"
    REJECTED = "rejected"
    INCONCLUSIVE = "inconclusive"


class ConfidenceLevel(StrEnum):
    INSUFFICIENT = "insufficient"
    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TimestampPrecision(StrEnum):
    EXACT = "exact"
    SECOND = "second"
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"
    UNKNOWN = "unknown"


class DependencyRelationship(StrEnum):
    DATA_FLOW = "data_flow"
    API_CALL = "api_call"
    AUTHENTICATION = "authentication"
    CONFIGURATION = "configuration"
    RUNTIME_DEPENDENCY = "runtime_dependency"
    OTHER = "other"


class ToolExecutionStatus(StrEnum):
    PARTIAL = "partial"
    BUDGET_EXHAUSTED = "budget_exhausted"
    SUCCESS = "succeeded"
    DENIED = "rejected"
    TIMEOUT = "timed_out"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    REJECTED = "rejected"
    TIMED_OUT = "timed_out"


class WorkflowStage(StrEnum):
    RECEIVED = "received"
    VALIDATED = "validated"
    COLLECTING_EVIDENCE = "collecting_evidence"
    DETECTING = "detecting"
    INVESTIGATING = "investigating"
    DIAGNOSING = "diagnosing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    TERMINATED = "terminated"


class TerminationReason(StrEnum):
    COMPLETED = "completed"
    BUDGET_EXHAUSTED = "budget_exhausted"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    SECURITY_POLICY_REJECTED = "security_policy_rejected"
    TOOL_FAILURE = "tool_failure"
    MANUAL_STOP = "manual_stop"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    CONTRADICTED = "contradicted"
    INCONCLUSIVE = "inconclusive"
