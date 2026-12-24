"""Bounded, administrator-configured read-only local log connector."""

from __future__ import annotations

from datetime import UTC, datetime
from stat import S_ISREG

from app.config import Settings
from app.ingestion import EvidenceUpload, UploadRequest, normalize_upload
from app.tools.registry import Observation

MAX_LIVE_BYTES = 512 * 1024


class LiveLogSource:
    def __init__(self, settings: Settings):
        self.path = settings.live_log_path
        self.resource = settings.live_log_resource

    @property
    def configured(self) -> bool:
        return self.path is not None and self.resource is not None

    def snapshot(self) -> tuple[list[Observation], int, bool]:
        if not self.configured:
            return [], 0, False
        try:
            path = self.path.resolve(strict=True)
            info = path.stat()
            if not S_ISREG(info.st_mode):
                return [], 0, False
            with path.open("rb") as stream:
                start = max(0, info.st_size - MAX_LIVE_BYTES)
                stream.seek(start)
                data = stream.read(MAX_LIVE_BYTES + 1)
            if start and b"\n" in data:
                data = data[data.index(b"\n") + 1 :]
            content = data[:MAX_LIVE_BYTES].decode("utf-8-sig", errors="strict")
        except (OSError, UnicodeError, RuntimeError, ValueError):
            return [], 0, False
        filename = path.name if path.suffix.casefold() in {".log", ".txt"} else "live-source.jsonl"
        request = UploadRequest(
            signal_resource=self.resource,
            files=[
                EvidenceUpload(
                    filename=filename,
                    category="application_logs",
                    content=content,
                    field_mapping={"resource": "__signal_resource__"},
                )
            ],
        )
        normalized = normalize_upload(request)
        observations = normalized.records.get("logs", {}).get(self.resource, [])
        observations = [
            item.model_copy(
                update={
                    "locator": f"live:{item.locator.removeprefix('upload:')}",
                    "metadata": {
                        "ingestion": "live_monitored_file",
                        "category": "application_logs",
                        "filename": path.name,
                        "record_reference": item.metadata.get("record_reference", 0),
                    },
                }
            )
            for item in observations
        ]
        return observations[-100:], normalized.summary.rejected_records, True

    @staticmethod
    def recent(record: Observation, *, now: datetime | None = None) -> bool:
        if record.timestamp is None:
            return False
        current = now or datetime.now(UTC)
        age = (current - record.timestamp).total_seconds()
        return -60 <= age <= 900
