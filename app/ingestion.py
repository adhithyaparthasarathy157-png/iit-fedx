"""Bounded normalization for untrusted, per-investigation evidence uploads."""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from pathlib import PurePosixPath
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field, field_validator, model_validator

from app.adapters.models import SCHEMAS, instant
from app.schemas.base import StrictModel
from app.schemas.signal import AbnormalSignal
from app.security.redaction import sanitize_mapping
from app.tools.registry import (
    OPERATIONS,
    Batch,
    Definition,
    Observation,
    ReadContext,
    Registry,
    ScopedReader,
)

Category = Literal[
    "application_logs",
    "infrastructure_logs",
    "metrics",
    "pipeline_history",
    "schema_snapshots",
    "database_errors",
    "configuration_history",
    "deployment_history",
    "permission_observations",
    "dependency_relationships",
    "api_responses",
    "data_quality",
    "cloud_services",
    "historical_incidents",
]

CATEGORY_OPERATION = {
    "application_logs": "logs",
    "infrastructure_logs": "logs",
    "database_errors": "logs",
    "metrics": "metrics",
    "pipeline_history": "pipelines",
    "schema_snapshots": "schema",
    "configuration_history": "configuration",
    "deployment_history": "repository",
    "permission_observations": "configuration",
    "dependency_relationships": "dependencies",
    "api_responses": "cloud",
    "data_quality": "quality",
    "cloud_services": "cloud",
    "historical_incidents": "incidents",
}

MAX_FILES = 10
MAX_FILE_BYTES = 512 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_FILE_RECORDS = 5_000
MAX_TOTAL_RECORDS = 10_000
MAX_RECORD_BYTES = 32_768
MAX_MESSAGES = 5


class EvidenceUpload(StrictModel):
    filename: str = Field(min_length=1, max_length=256)
    category: Category | None = None
    content: str = Field(max_length=MAX_FILE_BYTES)
    field_mapping: dict[str, str] = Field(default_factory=dict, max_length=32)

    @field_validator("field_mapping")
    @classmethod
    def safe_mapping(cls, value):
        allowed = {
            "resource",
            "timestamp",
            "message",
            "status",
            "severity",
            "metric",
            "value",
            "unit",
            "pipeline",
            "dag",
            "run",
            "task",
            "started",
            "ended",
            "retry",
            "dataset",
            "table",
            "version",
            "columns",
            "contract",
            "commit",
            "parents",
            "files",
            "deployments",
            "environment",
            "settings",
            "changes",
            "target",
            "relationship",
            "service",
            "kind",
            "details",
            "check",
            "observed",
            "expected",
            "threshold",
            "outcome",
            "incident",
            "affected",
            "symptoms",
            "diagnosis",
            "resolution",
            "correlations",
            "id",
        }
        if any(
            key not in allowed or not source or len(source) > 128 for key, source in value.items()
        ):
            raise ValueError("invalid field mapping")
        return value


class UploadRequest(StrictModel):
    signal: AbnormalSignal | None = None
    signal_resource: str | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z][A-Za-z0-9_-]*$",
    )
    files: list[EvidenceUpload] = Field(min_length=1, max_length=MAX_FILES)

    @model_validator(mode="after")
    def has_scope(self):
        if self.signal is None and self.signal_resource is None:
            raise ValueError("signal or configured resource is required")
        if self.signal and self.signal_resource and self.signal.resource_id != self.signal_resource:
            raise ValueError("signal and source scope differ")
        return self

    @property
    def scope_resource(self) -> str:
        return self.signal.resource_id if self.signal else self.signal_resource

    @property
    def event_namespace(self) -> str:
        return (
            str(self.signal.signal_id) if self.signal else f"configured-live:{self.signal_resource}"
        )

    @field_validator("files")
    @classmethod
    def bounded_files(cls, value):
        if sum(len(item.content.encode("utf-8")) for item in value) > MAX_TOTAL_BYTES:
            raise ValueError("total evidence size exceeds 2 MiB")
        return value


class UploadItemResult(StrictModel):
    filename: str
    category: str | None
    accepted_records: int
    rejected_records: int
    messages: list[str]


class UploadPreview(StrictModel):
    files: list[UploadItemResult]
    accepted_records: int
    rejected_records: int
    usable: bool


class NormalizedUpload(StrictModel):
    summary: UploadPreview
    records: dict[str, dict[str, list[Observation]]]


ALIASES = {
    "resource": ("service", "component", "resource_name", "host", "system"),
    "timestamp": ("event_time", "created_at", "time", "observed_at", "datetime"),
    "message": ("description", "error", "text", "log", "detail"),
    "status": ("state", "result", "outcome", "run_status"),
    "severity": ("level", "priority"),
    "metric": ("metric_name", "name"),
    "value": ("observed", "measurement", "actual"),
    "pipeline": ("pipeline_name", "dag_id", "workflow"),
    "run": ("run_id", "execution_id"),
    "task": ("task_name", "step"),
    "dataset": ("dataset_name", "schema_name"),
    "table": ("table_name", "relation"),
    "version": ("schema_version", "config_version", "revision"),
    "commit": ("commit_hash", "revision_id", "deployment_id"),
    "target": ("downstream", "dependent", "to"),
    "relationship": ("relation_type", "edge_type"),
    "service": ("service_name", "provider"),
    "kind": ("type", "service_type"),
    "check": ("check_name", "rule"),
    "incident": ("incident_id", "ticket", "ticket_id"),
    "affected": ("affected_resources", "resources"),
    "symptoms": ("symptom", "description", "message"),
}


def safe_filename(value: str) -> str:
    leaf = PurePosixPath(value.replace("\\", "/")).name
    leaf = re.sub(r"[^A-Za-z0-9._ -]", "_", leaf).strip(" .")
    return leaf[:120] or "evidence"


def _rows(item: EvidenceUpload) -> tuple[list[dict], int, list[str]]:
    name = safe_filename(item.filename)
    data = item.content.encode("utf-8")
    if len(data) > MAX_FILE_BYTES:
        return [], 1, [f"{name}: file exceeds 512 KiB."]
    suffix = PurePosixPath(name.lower()).suffix
    invalid = 0
    messages = []
    result: list[dict] = []
    try:
        if suffix in {".jsonl", ".ndjson"}:
            for line_number, line in enumerate(item.content.splitlines(), 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict):
                        raise ValueError
                    result.append(row)
                except (ValueError, RecursionError):
                    invalid += 1
                    if len(messages) < MAX_MESSAGES:
                        messages.append(f"{name}, line {line_number}: malformed JSON object.")
        elif suffix == ".json":
            parsed = json.loads(item.content)
            result = parsed if isinstance(parsed, list) else [parsed]
            if any(not isinstance(row, dict) for row in result):
                raise ValueError
        elif suffix == ".csv":
            reader = csv.DictReader(io.StringIO(item.content, newline=""))
            if not reader.fieldnames or len(reader.fieldnames) > 128:
                raise ValueError
            result = [dict(row) for row in reader]
        elif suffix in {".log", ".txt"}:
            result = [{"message": line} for line in item.content.splitlines() if line.strip()]
        else:
            return [], 1, [f"{name}: choose JSON, JSONL, CSV or a text log file."]
    except (ValueError, RecursionError, csv.Error):
        return [], 1, [f"{name}: content is not valid for its file format."]
    if len(result) > MAX_FILE_RECORDS:
        invalid += len(result) - MAX_FILE_RECORDS
        result = result[:MAX_FILE_RECORDS]
        messages.append(f"{name}: limited to the first {MAX_FILE_RECORDS:,} records.")
    return result, invalid, messages[:MAX_MESSAGES]


def detect_category(filename: str, rows: list[dict]) -> Category | None:
    suffix = PurePosixPath(filename.lower()).suffix
    if suffix in {".log", ".txt"}:
        return "application_logs"
    keys = {str(key).casefold() for row in rows[:3] for key in row}
    signatures = [
        ({"columns", "table", "dataset"}, "schema_snapshots"),
        ({"pipeline", "run", "status"}, "pipeline_history"),
        ({"metric", "value"}, "metrics"),
        ({"target", "relationship"}, "dependency_relationships"),
        ({"settings", "environment"}, "configuration_history"),
        ({"commit", "files"}, "deployment_history"),
        ({"check", "observed"}, "data_quality"),
        ({"incident", "affected"}, "historical_incidents"),
        ({"service", "status", "kind"}, "cloud_services"),
        ({"message"}, "application_logs"),
    ]
    matches = [category for required, category in signatures if required <= keys]
    return matches[0] if len(matches) == 1 else None  # type: ignore[return-value]


def _mapped(raw: dict, item: EvidenceUpload, signal_resource: str) -> dict:
    row = {str(key).strip(): value for key, value in raw.items() if str(key).strip()}
    folded = {key.casefold(): key for key in row}
    result = dict(row)
    for canonical, source in item.field_mapping.items():
        if source == "__signal_resource__" and canonical == "resource":
            result[canonical] = signal_resource
        elif source.casefold() in folded:
            result[canonical] = row[folded[source.casefold()]]
        else:
            raise ValueError(f"mapped field for {canonical} was not present")
    folded = {key.casefold(): key for key in result}
    if "correlations" not in folded:
        correlation_source = folded.get("correlation_id") or folded.get("trace_id")
        if correlation_source:
            result["correlations"] = {"event": result[correlation_source]}
    folded = {key.casefold(): key for key in result}
    for canonical, aliases in ALIASES.items():
        if canonical.casefold() in folded:
            continue
        for alias in aliases:
            source = folded.get(alias.casefold())
            if source is not None:
                result[canonical] = result[source]
                break
    if isinstance(result.get("timestamp"), str) and result["timestamp"].strip():
        result["timestamp"] = instant(result["timestamp"])
    for key in (
        "columns",
        "settings",
        "changes",
        "files",
        "deployments",
        "parents",
        "affected",
        "details",
        "payload",
    ):
        if isinstance(result.get(key), str) and result[key].strip().startswith(("{", "[")):
            result[key] = json.loads(result[key])
    for key in ("value", "threshold", "retry", "observed", "expected", "nullable"):
        if isinstance(result.get(key), str):
            try:
                result[key] = json.loads(result[key])
            except ValueError:
                pass
    return result


def normalize_upload(request: UploadRequest) -> NormalizedUpload:
    total_accepted = total_rejected = 0
    total_records = 0
    item_results = []
    records: dict[str, dict[str, list[Observation]]] = defaultdict(lambda: defaultdict(list))
    for item in request.files:
        filename = safe_filename(item.filename)
        rows, rejected, messages = _rows(item)
        category = item.category or detect_category(filename, rows)
        if category is None:
            rejected += len(rows)
            if rows:
                messages.append(f"{filename}: choose a category; detection was ambiguous.")
            item_results.append(
                UploadItemResult(
                    filename=filename,
                    category=None,
                    accepted_records=0,
                    rejected_records=rejected,
                    messages=messages[:MAX_MESSAGES],
                )
            )
            total_rejected += rejected
            continue
        operation = CATEGORY_OPERATION[category]
        model = SCHEMAS[operation][0]
        accepted = 0
        for position, raw in enumerate(rows, 1):
            if total_records >= MAX_TOTAL_RECORDS:
                rejected += len(rows) - position + 1
                messages.append(f"{filename}: investigation record limit reached.")
                break
            try:
                mapped = _mapped(raw, item, request.scope_resource)
                fields = set(model.model_fields)
                extras = {key: value for key, value in mapped.items() if key not in fields}
                values = {key: value for key, value in mapped.items() if key in fields}
                if "resource" not in values:
                    raise ValueError("map a resource field or explicitly use the signal resource")
                if "payload" in fields and extras:
                    values["payload"] = {**values.get("payload", {}), **extras}
                elif "details" in fields and extras:
                    values["details"] = {**values.get("details", {}), **extras}
                elif "metadata" in fields and extras:
                    values["metadata"] = {**values.get("metadata", {}), **extras}
                record = model.model_validate(values)
                content = sanitize_mapping(record.model_dump(mode="json", exclude_none=True))
                serialized = json.dumps(
                    content, ensure_ascii=False, separators=(",", ":"), allow_nan=False
                )
                if len(serialized.encode("utf-8")) > MAX_RECORD_BYTES:
                    raise ValueError("record exceeds 32 KiB")
                resource = record.resource
                locator = f"upload:{filename}#record={position}"
                observation = Observation(
                    event_id=uuid5(NAMESPACE_URL, f"{request.event_namespace}/{locator}"),
                    timestamp=record.timestamp,
                    locator=locator,
                    content=serialized,
                    metadata={
                        "ingestion": "uploaded",
                        "category": category,
                        "filename": filename,
                        "record_reference": position,
                    },
                )
                records[operation][resource].append(observation)
                accepted += 1
                total_records += 1
            except (ValueError, TypeError, RecursionError, OverflowError):
                rejected += 1
                if len(messages) < MAX_MESSAGES:
                    messages.append(
                        f"{filename}, record {position}: fields or category are invalid."
                    )
        total_accepted += accepted
        total_rejected += rejected
        item_results.append(
            UploadItemResult(
                filename=filename,
                category=category,
                accepted_records=accepted,
                rejected_records=rejected,
                messages=messages[:MAX_MESSAGES],
            )
        )
    return NormalizedUpload(
        summary=UploadPreview(
            files=item_results,
            accepted_records=total_accepted,
            rejected_records=total_rejected,
            usable=total_accepted > 0,
        ),
        records={op: dict(resources) for op, resources in records.items()},
    )


def register_uploaded(
    registry: Registry,
    grouped: dict[str, dict[str, list[Observation]]],
    *,
    prefix: Literal["upload", "live"] = "upload",
) -> None:
    for operation, resources in grouped.items():
        definition = Definition(
            tool_name=prefix + "_" + operation,
            description=("Isolated uploaded " if prefix == "upload" else "Configured live ")
            + operation
            + " observations",
            operation=operation,
            version=f"{prefix}-v1",
            capabilities={OPERATIONS[operation][0]},
            allowed_resource_patterns=tuple(resources),
            timeout=2,
            input_schema=SCHEMAS[operation][1],
        )

        def read(
            resource: str, query, context: ReadContext, *, rows=resources, op=operation
        ) -> bytes:
            selected = []
            candidates = rows.get(resource, [])
            if op == "dependencies":
                candidates = [item for values in rows.values() for item in values]
            for item in candidates:
                if context.expired():
                    break
                if item.timestamp and query.start and item.timestamp < query.start:
                    continue
                if item.timestamp and query.end and item.timestamp >= query.end:
                    continue
                if op == "dependencies":
                    try:
                        edge = json.loads(item.content)
                    except (ValueError, TypeError):
                        continue
                    endpoints = {edge.get("resource"), edge.get("target")}
                    if resource not in endpoints or not endpoints <= context.resources:
                        continue
                selected.append(item)
            page = selected[query.offset : query.offset + query.limit]
            return (
                Batch(records=page, truncated=query.offset + len(page) < len(selected))
                .model_dump_json()
                .encode()
            )

        registry.register(definition, ScopedReader(read))
