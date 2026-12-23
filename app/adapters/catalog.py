"""Trusted composition of offline readers into the existing gateway."""

import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field, model_validator

from app.adapters.loaders import MAX_ROWS, Source, check_fields, parse, read_bytes, resolve, rows
from app.adapters.models import (
    SCHEMAS,
    Commit,
    Configuration,
    Edge,
    History,
    Pipeline,
    Query,
    Row,
    Schema,
    instant,
)
from app.schemas.base import StrictModel
from app.security.redaction import sanitize_mapping
from app.tools.registry import (
    OPERATIONS,
    Batch,
    Definition,
    Observation,
    ReadContext,
    Registry,
    ScopedReader,
    SourceError,
)


class Catalog(StrictModel, frozen=True):
    sources: tuple[Source, ...] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def distinct(self):
        if len({s.source for s in self.sources}) != len(self.sources):
            raise ValueError("duplicate source")
        return self

    @classmethod
    def load(cls, root: Path, manifest="manifest.json"):
        root = root.resolve(strict=True)
        try:
            data = read_bytes(resolve(root, manifest), 262144)
            catalog = cls.model_validate(parse(data.decode("utf-8-sig")))
            for source in catalog.sources:
                resolve(root, source.location)
            return catalog
        except (OSError, ValueError, RecursionError, RuntimeError):
            raise ValueError("invalid catalog or dataset location") from None

    def register(self, registry: Registry, root: Path, database: Path):
        root = root.resolve(strict=True)
        if not root.is_dir() or database.resolve().is_relative_to(root):
            raise ValueError("source and runtime storage must be separate")
        existing = registry.snapshot()
        for source in self.sources:
            resolve(root, source.location)
            if source.source in existing:
                raise ValueError("duplicate source")
        for source in self.sources:
            definition = Definition(
                tool_name=source.source,
                version=source.version,
                operation=source.category,
                description="Offline " + source.category,
                capabilities={OPERATIONS[source.category][0]},
                allowed_resource_patterns=source.resources,
                timeout=source.timeout,
                input_schema=SCHEMAS[source.category][1],
            )
            registry.register(definition, ScopedReader(reader(root, source.model_copy(deep=True))))


def normalize(raw, source: Source) -> Row:
    if not isinstance(raw, dict):
        raise ValueError("expected object")
    check_fields(raw)
    model = SCHEMAS[source.category][0]
    mapped = {
        canonical: raw.get(source.mapping.get(canonical, canonical))
        for canonical in model.model_fields
    }
    values = {}
    for key, value in mapped.items():
        if value is None or (source.format == "csv" and value == ""):
            continue
        if key in {"timestamp", "started", "ended"}:
            value = instant(value, source.timezone)
        elif source.format == "csv" and key in {
            "retry",
            "value",
            "metadata",
            "correlations",
            "payload",
            "labels",
            "columns",
            "upstream",
            "downstream",
            "resources",
            "parents",
            "files",
            "diff",
            "deployments",
            "settings",
            "changes",
            "details",
            "affected",
            "observed",
            "expected",
            "threshold",
        }:
            value = parse(value)
            check_fields(value)
        values[key] = value
    result = model.model_validate(values)
    if len(result.model_dump_json(exclude_none=True).encode()) > 32768:
        raise ValueError("row exceeds normalization limit")
    return result


def identity_key(row):
    if row.id:
        return row.id
    if isinstance(row, Commit):
        return row.commit
    if isinstance(row, History):
        return row.incident
    if isinstance(row, Configuration):
        return (row.environment, row.version)
    if isinstance(row, Schema):
        return (row.dataset, row.table, row.version)
    return None


def authorized(row, resource, query, scope):
    if isinstance(row, Edge):
        if row.target not in scope or row.resource not in scope:
            return False
        return (query.direction != "downstream" and row.target == resource) or (
            query.direction != "upstream" and row.resource == resource
        )
    return row.resource == resource


def matches(row: Row, query: Query):
    if query.start and (not row.timestamp or row.timestamp < query.start):
        return False
    if query.end and (not row.timestamp or row.timestamp >= query.end):
        return False
    if query.correlation and query.correlation not in row.correlations.values():
        return False
    for field in ("severity", "metric", "version", "commit"):
        wanted = getattr(query, field, None)
        if wanted and getattr(row, field) != wanted:
            return False
    return not isinstance(row, Commit) or not query.file or query.file in row.files


def observation(row, source, event, position, native):
    fields = row.model_dump(mode="json", exclude_none=True)
    if isinstance(row, History):
        fields["historical_context"] = True
    if isinstance(row, Pipeline):
        fields["normalized_status"] = row.status.casefold()
    if isinstance(row, Edge):
        fields["upstream"] = row.resource
        fields["downstream"] = row.target
    safe = sanitize_mapping(fields)
    content = json.dumps(
        safe, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return Observation(
        event_id=event,
        timestamp=row.timestamp,
        locator=f"offline:{source.source}:{event}",
        content=content,
        metadata={
            "source": source.source,
            "category": source.category,
            "schema_version": source.version,
            "source_timezone": source.timezone,
            "position": position,
            "native_identity": bool(native),
            "fields": fields,
            "warnings": [] if row.timestamp else ["missing_timestamp"],
        },
    )


def reader(root: Path, source: Source):
    def read(resource: str, query: Query, context: ReadContext):
        if not source.available:
            raise SourceError("source_unavailable")
        try:
            path = resolve(root, source.location)
        except (ValueError, OSError, RuntimeError):
            raise SourceError("source_unavailable") from None
        data = read_bytes(path)
        digest = sha256(data).hexdigest()
        scope = context.resources.intersection(source.resources)
        selected = []
        invalid = 0
        seen = set()
        for position, raw in enumerate(rows(data, source), 1):
            if context.expired():
                raise TimeoutError
            if position > MAX_ROWS:
                raise SourceError("dataset_too_large")
            try:
                row = normalize(raw, source)
                if not authorized(row, resource, query, scope):
                    continue
                native = identity_key(row)
                identity = [
                    source.source,
                    row.resource,
                    native or {"file": digest, "row": position},
                ]
                event = uuid5(NAMESPACE_URL, json.dumps(identity))
                if event in seen:
                    raise ValueError("duplicate native identity")
                seen.add(event)
                if query.event_id and query.event_id not in (native, str(event)):
                    continue
                if matches(row, query):
                    selected.append(
                        (
                            row.timestamp or datetime.max.replace(tzinfo=UTC),
                            position,
                            row,
                            event,
                            native,
                        )
                    )
            except (ValueError, OverflowError, RecursionError):
                invalid += 1
        selected.sort(key=lambda x: (x[2].timestamp is None, x[0], x[1]))
        records = []
        size = 0
        for _, position, row, event, native in selected[query.offset : query.offset + query.limit]:
            if context.expired():
                raise TimeoutError
            item = observation(row, source, event, position, native)
            size += len(item.model_dump_json().encode())
            if size > context.max_bytes:
                raise SourceError("response_too_large")
            records.append(item)
        return (
            Batch(
                records=records,
                partial=bool(invalid),
                invalid_records=invalid,
                truncated=len(selected) > query.offset + len(records),
            )
            .model_dump_json()
            .encode()
        )

    return read
