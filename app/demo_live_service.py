"""Local HTTP telemetry demo. Every exposed route is synthetic and GET-only."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import urlopen
from uuid import UUID

from app.adapters.models import SCHEMAS, instant
from app.config import Settings
from app.evidence.store import SQLiteStore
from app.schemas.signal import AbnormalSignal
from app.tools.registry import (
    OPERATIONS,
    Batch,
    Definition,
    Observation,
    ReadContext,
    Registry,
    ScopedReader,
)
from app.workflow.application import InvestigationConfiguration, investigate_incident

RESOURCE = "route-load"
EVENTS = {
    "pipelines": [
        {
            "pipeline": "route-load",
            "run": "run-2026-04-01",
            "task": "extract",
            "status": "failed",
            "timestamp": "2026-04-01T11:00:00Z",
        },
        {
            "pipeline": "route-load",
            "run": "run-2026-04-01",
            "task": "publish",
            "upstream": ["extract"],
            "status": "upstream_failed",
            "timestamp": "2026-04-01T11:01:00Z",
        },
    ],
}


def _handler():
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parts = urlsplit(self.path)
            route = parts.path.split("/")
            if len(route) != 4 or route[:2] != ["", "telemetry"]:
                self.send_error(404)
                return
            operation, resource = route[2:]
            if operation not in EVENTS or resource != RESOURCE:
                self.send_error(404)
                return
            try:
                query = SCHEMAS[operation][1].model_validate(
                    {key: values[0] for key, values in parse_qs(parts.query).items()},
                    strict=False,
                )
                rows = []
                for index, fields in enumerate(EVENTS[operation]):
                    timestamp = instant(fields.get("timestamp", "2026-04-01T11:00:00Z"))
                    if query.start and timestamp < query.start:
                        continue
                    if query.end and timestamp >= query.end:
                        continue
                    rows.append(
                        Observation(
                            event_id=UUID(int=100 * (list(EVENTS).index(operation) + 1) + index),
                            timestamp=timestamp,
                            locator=f"local-service:{operation}:{index}",
                            content=json.dumps({"resource": RESOURCE, **fields}),
                            metadata={"service": "synthetic-loopback-telemetry"},
                        )
                    )
                body = (
                    Batch(records=rows[query.offset : query.offset + query.limit])
                    .model_dump_json()
                    .encode()
                )
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (ValueError, TypeError):
                self.send_error(400)

        def log_message(self, _format, *_args):
            return

    return Handler


def _live_reader(base_url: str, operation: str):
    def read(resource, params, context: ReadContext):
        if resource != RESOURCE or context.expired():
            raise TimeoutError
        query = urlencode(params.model_dump(mode="json", exclude_none=True))
        url = f"{base_url}/telemetry/{operation}/{quote(resource, safe='')}?{query}"
        with urlopen(url, timeout=2) as response:
            body = response.read(context.max_bytes + 1)
        if len(body) > context.max_bytes:
            raise ValueError("local response too large")
        return body

    return ScopedReader(read)


def demo():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _handler())
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    temporary = TemporaryDirectory()
    try:
        host, port = server.server_address
        if host != "127.0.0.1":
            raise RuntimeError("demo service did not bind to loopback")
        base_url = f"http://127.0.0.1:{port}"
        settings = Settings(_env_file=None, database_path=Path(temporary.name) / "live-demo.db")
        store = SQLiteStore(settings.database_path)
        signal = AbnormalSignal(
            source="local-monitor",
            resource_id=RESOURCE,
            timestamp="2026-04-01T11:00:00Z",
            message="pipeline task failed",
        )
        registry = Registry()
        for operation in EVENTS:
            registry.register(
                Definition(
                    tool_name="live_" + operation,
                    description="Synthetic loopback " + operation,
                    operation=operation,
                    version="demo-v1",
                    capabilities={OPERATIONS[operation][0]},
                    allowed_resource_patterns=(RESOURCE,),
                    timeout=3,
                    input_schema=SCHEMAS[operation][1],
                ),
                _live_reader(base_url, operation),
            )
        report = investigate_incident(
            signal,
            InvestigationConfiguration(
                settings, store, registry, frozenset({RESOURCE}), initial_reads=2
            ),
        )
        selected = [c.operation for c in store.history(report.investigation_id)]
        print("service", base_url, "(loopback only)")
        print("selected reads", selected)
        print("retrieved evidence", len(report.evidence_references))
        print(
            "evidence rows",
            [
                (str(fact.evidence_id), fact.resource_id, fact.sanitized_content)
                for fact in store.list_evidence(report.investigation_id)
            ],
        )
        print("diagnosis", report.diagnosis.resolution, report.diagnosis.proximate_cause)
        print(
            "candidates",
            [
                (item.proposed_failure_domain.value, item.supporting_evidence_ids)
                for item in report.diagnosis.alternative_hypotheses
            ],
        )
        print("missing evidence", report.missing_evidence)
        print(
            "calls",
            report.execution.usage.tool_calls,
            "model calls",
            report.execution.usage.model_calls,
        )
        return report
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        temporary.cleanup()


if __name__ == "__main__":
    demo()
