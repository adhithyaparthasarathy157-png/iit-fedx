"""Canonical source rows and narrow category-specific selectors."""

import re
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from pydantic import Field, FiniteFloat, JsonValue, field_validator, model_validator

from app.schemas.base import StrictModel, require_aware_utc
from app.tools.registry import PagedParams, Slug

Text = Annotated[str, Field(min_length=1, max_length=8192)]
Identifier = Annotated[str, Field(min_length=1, max_length=256)]
Attributes = dict[str, JsonValue]


def instant(value: str, zone: str | None = None) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"
        r"(?:Z|[+-](?:[01]\d|2[0-3]):?[0-5]\d)?",
        value,
    ):
        raise ValueError("expected ISO date and time")
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None and zone:
        minutes = (
            0
            if zone == "UTC"
            else (int(zone[1:3]) * 60 + int(zone[4:])) * (-1 if zone[0] == "-" else 1)
        )
        dt = dt.replace(tzinfo=timezone(timedelta(minutes=minutes)))
    try:
        return require_aware_utc(dt)
    except OverflowError:
        raise ValueError("timestamp out of range") from None


class Query(PagedParams):
    start: datetime | None = None
    end: datetime | None = None
    event_id: Identifier | None = None
    correlation: Identifier | None = None

    @field_validator("start", "end", mode="before")
    @classmethod
    def parse_time(cls, value):
        return instant(value) if value is not None else None

    @model_validator(mode="after")
    def interval(self):
        if self.start and self.end and self.start >= self.end:
            raise ValueError("empty range")
        return self


class LogQuery(Query):
    severity: Identifier | None = None


class MetricQuery(Query):
    metric: Identifier | None = None


class VersionQuery(Query):
    version: Identifier | None = None


class RepoQuery(Query):
    commit: Identifier | None = None
    file: Identifier | None = None


class EdgeQuery(Query):
    direction: Literal["upstream", "downstream", "both"] = "both"


class Row(StrictModel):
    resource: Slug
    id: Identifier | None = None
    timestamp: datetime | None = None
    correlations: dict[str, Identifier] = Field(default_factory=dict)
    metadata: Attributes = Field(default_factory=dict)


class Log(Row):
    message: Text
    severity: Identifier | None = None
    error_code: Identifier | None = None
    payload: Attributes = Field(default_factory=dict)


class Metric(Row):
    metric: Identifier
    value: FiniteFloat = Field(strict=True)
    unit: Identifier | None = None
    labels: Attributes = Field(default_factory=dict)


class Column(StrictModel):
    name: Identifier
    type: Identifier
    nullable: bool = Field(strict=True)
    constraints: list[Text] = Field(default_factory=list)


class Schema(Row):
    dataset: Identifier
    table: Identifier
    version: Identifier
    columns: list[Column] = Field(min_length=1)
    contract: Identifier | None = None


class Pipeline(Row):
    pipeline: Identifier
    dag: Identifier | None = None
    run: Identifier
    task: Identifier | None = None
    status: Identifier
    started: datetime | None = None
    ended: datetime | None = None
    retry: int | None = Field(default=None, ge=0, strict=True)
    upstream: list[Identifier] = Field(default_factory=list)
    downstream: list[Identifier] = Field(default_factory=list)
    resources: list[Identifier] = Field(default_factory=list)
    message: Text | None = None

    @model_validator(mode="after")
    def chronological(self):
        if self.started and self.ended and self.ended < self.started:
            raise ValueError("invalid run interval")
        return self


class Commit(Row):
    commit: Identifier
    parents: list[Identifier] = Field(default_factory=list)
    files: list[Identifier] = Field(default_factory=list)
    message: Text
    excerpt: Text | None = None
    diff: Attributes = Field(default_factory=dict)
    deployments: list[Identifier] = Field(default_factory=list)


class Configuration(Row):
    version: Identifier
    environment: Identifier
    settings: Attributes
    changes: Attributes = Field(default_factory=dict)


class Edge(Row):
    # resource is the upstream provider
    target: Slug
    relationship: Identifier


class Cloud(Row):
    kind: Identifier
    service: Identifier
    status: Identifier
    job: Identifier | None = None
    message: Text | None = None
    details: Attributes = Field(default_factory=dict)


class Quality(Row):
    check: Identifier
    observed: str | int | float | bool
    expected: str | int | float | bool | None = None
    threshold: str | int | float | None = None
    outcome: Identifier | None = None


class History(Row):
    incident: Identifier
    affected: list[Identifier]
    symptoms: Text
    diagnosis: Text | None = None
    resolution: Text | None = None


SCHEMAS = {
    "logs": (Log, LogQuery),
    "metrics": (Metric, MetricQuery),
    "schema": (Schema, VersionQuery),
    "pipelines": (Pipeline, Query),
    "repository": (Commit, RepoQuery),
    "configuration": (Configuration, VersionQuery),
    "dependencies": (Edge, EdgeQuery),
    "cloud": (Cloud, Query),
    "quality": (Quality, Query),
    "incidents": (History, Query),
}
