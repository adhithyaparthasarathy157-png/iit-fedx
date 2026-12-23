"""Bounded local reads. The trusted root must be immutable to investigators."""

import csv
import io
import json
import math
import re
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from app.adapters.models import SCHEMAS, Identifier
from app.schemas.base import StrictModel
from app.tools.registry import Slug, SourceError

MAX_BYTES = 2_097_152
MAX_ROWS = 10000
MAX_FIELD = 8192


class Source(StrictModel, frozen=True):
    source: Slug
    category: Slug
    format: Literal["json", "jsonl", "ndjson", "csv"]
    resources: tuple[Slug, ...] = Field(min_length=1)
    location: str = Field(min_length=1, max_length=512, repr=False)
    version: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    timezone: str | None = Field(default=None, pattern=r"^(UTC|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$")
    mapping: dict[str, Identifier] = Field(default_factory=dict)
    records_key: Identifier | None = None
    available: bool = Field(default=True, strict=True)
    timeout: float = Field(default=3, gt=0, le=30)

    @model_validator(mode="after")
    def validate_source(self):
        if self.category not in SCHEMAS or len(set(self.resources)) != len(self.resources):
            raise ValueError("invalid source declaration")
        fields = SCHEMAS[self.category][0].model_fields
        names = {self.mapping.get(k, k) for k in fields}
        if self.mapping.keys() - fields.keys() or len(names) != len(fields):
            raise ValueError("invalid field mapping")
        if self.records_key and self.format != "json":
            raise ValueError("records_key requires JSON")
        parts = self.location.split("/")
        if any(
            not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", p)
            or p.endswith(".")
            or Path(p).is_reserved()
            for p in parts
        ):
            raise ValueError("invalid dataset name")
        suffixes = (
            (".jsonl", ".ndjson") if self.format in {"jsonl", "ndjson"} else ("." + self.format,)
        )
        if not self.location.lower().endswith(suffixes):
            raise ValueError("invalid dataset extension")
        return self


def resolve(root: Path, name: str) -> Path:
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError("dataset outside authorized root")
    return path


def read_bytes(path: Path, limit=MAX_BYTES):
    try:
        if not path.is_file():
            raise SourceError("source_unavailable")
        with path.open("rb") as handle:
            data = handle.read(limit + 1)
    except OSError:
        raise SourceError("source_unavailable") from None
    if len(data) > limit:
        raise SourceError("dataset_too_large")
    return data


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def parse(text):
    return json.loads(text, object_pairs_hook=unique)


def check_fields(value, depth=0):
    if depth > 12 or (isinstance(value, str) and len(value) > MAX_FIELD):
        raise ValueError("field limit")
    if isinstance(value, str):
        value.encode("utf-8")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite value")
    if isinstance(value, dict):
        for k, v in value.items():
            check_fields(k, depth + 1)
            check_fields(v, depth + 1)
    elif isinstance(value, list):
        for v in value:
            check_fields(v, depth + 1)


def rows(data: bytes, spec: Source):
    try:
        text = data.decode("utf-8-sig")
        if not text.strip():
            return
        if spec.format == "json":
            value = parse(text)
            if spec.records_key:
                if not isinstance(value, dict) or not isinstance(value.get(spec.records_key), list):
                    raise ValueError
                value = value[spec.records_key]
            if isinstance(value, dict):
                value = [value]
            if not isinstance(value, list):
                raise ValueError
            yield from value
        elif spec.format == "csv":
            reader = csv.reader(io.StringIO(text, newline=""), strict=True)
            header = next(reader)
            if not all(header) or len(header) != len(set(header)):
                raise ValueError
            check_fields(header)
            for cells in reader:
                if not cells:
                    continue
                yield dict(zip(header, cells, strict=True)) if len(cells) == len(header) else None
        else:
            for line in io.StringIO(text):
                if line.strip():
                    try:
                        item = parse(line)
                    except (ValueError, RecursionError):
                        item = None
                    yield item
    except (csv.Error, ValueError, RecursionError):
        raise SourceError("invalid_dataset") from None
