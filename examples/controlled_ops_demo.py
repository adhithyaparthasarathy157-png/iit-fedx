"""Run an isolated shipment processor and let NEXUS read its telemetry catalog."""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4


def _stamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _append(path: Path, event: dict) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(event, separators=(",", ":")) + "\n")


def _schema_snapshot(
    connection: sqlite3.Connection, version: str, timestamp: datetime, job_id: str
) -> dict:
    columns = [
        {
            "name": row[1],
            "type": row[2],
            "nullable": not bool(row[3]),
            "constraints": ["primary key"] if bool(row[5]) else [],
        }
        for row in connection.execute("PRAGMA table_info(shipments)")
    ]
    return {
        "id": f"{job_id}-{version}",
        "resource": "shipment-processor",
        "dataset": "landing",
        "table": "shipments",
        "version": version,
        "timestamp": _stamp(timestamp),
        "correlations": {"job": job_id},
        "columns": columns,
    }


def _source_manifest() -> dict:
    return {
        "sources": [
            {
                "source": "demo_schema_history",
                "category": "schema",
                "version": "v1",
                "resources": ["shipment-processor"],
                "format": "json",
                "location": "schema.json",
                "records_key": "snapshots",
            },
            {
                "source": "demo_processor_logs",
                "category": "logs",
                "version": "v1",
                "resources": ["shipment-processor"],
                "format": "jsonl",
                "location": "logs.jsonl",
            },
        ]
    }


def prepare(root: Path) -> tuple[Path, Path, str, str]:
    root.mkdir(parents=True, exist_ok=False)
    db_path = root / "shipments.sqlite"
    catalog_path = root / "catalog"
    catalog_path.mkdir()
    log_path = catalog_path / "logs.jsonl"
    log_path.write_text("", encoding="utf-8")
    job_id = f"shipment-job-{uuid4().hex[:8]}"
    snapshots = []
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE shipments (shipment_id TEXT PRIMARY KEY, zone TEXT NOT NULL)"
        )
        connection.executemany(
            "INSERT INTO shipments VALUES (?, ?)",
            [("S-101", "north"), ("S-102", "south")],
        )
        connection.commit()

        before = datetime.now(UTC) - timedelta(seconds=20)
        snapshots.append(_schema_snapshot(connection, "rev1", before, job_id))
        result = connection.execute(
            "SELECT shipment_id, zone FROM shipments ORDER BY shipment_id"
        ).fetchall()
        _append(
            log_path,
            {
                "id": f"{job_id}-initial",
                "timestamp": _stamp(before),
                "resource": "shipment-processor",
                "severity": "INFO",
                "message": f"Shipment transformation completed with {len(result)} rows",
                "error_code": "SHIPMENT_TRANSFORM",
                "correlations": {"job": job_id},
                "payload": {"run_id": f"{job_id}-initial", "status": "succeeded"},
            },
        )

        changed_at = datetime.now(UTC) - timedelta(seconds=9)
        connection.execute("ALTER TABLE shipments RENAME COLUMN zone TO region")
        connection.commit()
        snapshots.append(_schema_snapshot(connection, "rev2", changed_at, job_id))
        failed_at = changed_at + timedelta(seconds=1)
        try:
            connection.execute(
                "SELECT shipment_id, zone FROM shipments ORDER BY shipment_id"
            ).fetchall()
        except sqlite3.OperationalError as exc:
            message = f"Shipment transformation failed on landing.shipments: {exc}"
            _append(
                log_path,
                {
                    "id": f"{job_id}-broken",
                    "timestamp": _stamp(failed_at),
                    "resource": "shipment-processor",
                    "severity": "ERROR",
                    "message": message,
                    "error_code": "SHIPMENT_TRANSFORM",
                    "correlations": {"job": job_id},
                    "payload": {"run_id": f"{job_id}-broken", "status": "failed"},
                },
            )
        else:
            raise RuntimeError("The expected schema mismatch did not occur")

    finally:
        connection.close()

    (catalog_path / "schema.json").write_text(
        json.dumps({"snapshots": snapshots}, indent=2) + "\n", encoding="utf-8"
    )
    (catalog_path / "manifest.json").write_text(
        json.dumps(_source_manifest(), indent=2) + "\n", encoding="utf-8"
    )
    print(f"Controlled processor database: {db_path}")
    print(f"Actual execution telemetry: {log_path}")
    print(f"Observed schema history: {catalog_path / 'schema.json'}")
    print("Executed successful baseline -> schema change -> SQLite query failure")
    print("Producer left in failed state; NEXUS has read access to the catalog only")
    return db_path, catalog_path, _stamp(failed_at), job_id


def investigate(base_url: str, catalog_path: Path, failure_time: str, job_id: str) -> dict:
    payload = {
        "source": "shipment-processor-monitor",
        "resource_id": "shipment-processor",
        "timestamp": failure_time,
        "message": "Shipment transformation exceeded its expected run outcome",
        "severity_hint": "high",
        "correlation_id": job_id,
    }
    request = Request(
        f"{base_url.rstrip('/')}/investigations?mode=offline_deterministic",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            report = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"NEXUS investigation request failed: {exc}") from exc
    assessment = report["assessment"]
    diagnosis = report["diagnosis"]
    cited = {item["evidence_id"] for item in report["evidence_references"]}
    failure_evidence = [
        finding
        for finding in assessment["findings"]
        if "schema contract failure" in finding["symptom"].casefold()
    ]
    assert report["incident_status"] == "confirmed", report["incident_status"]
    assert "schema_contract" in report["failure_domains"], report["failure_domains"]
    assert failure_evidence, assessment["findings"]
    assert all(set(finding["evidence_ids"]) <= cited for finding in failure_evidence)
    assert diagnosis["verification_status"] == "verified", diagnosis
    assert diagnosis["root_cause_description"], "observed schema history must support a cause"
    assert any(
        claim["verification_status"] == "verified" and claim["role"] == "originating_root_cause"
        for claim in diagnosis["causal_claims"]
    ), diagnosis["causal_claims"]
    print(f"NEXUS investigation: {report['investigation_id']}")
    print(
        f"Outcome: {report['incident_status']} / {report['severity']} / "
        f"{report['failure_domains']} ({report['completion_status']})"
    )
    print(f"Verified failure evidence: {len(failure_evidence)} finding(s)")
    print(f"Verified root cause from retrieved observations: {diagnosis['root_cause_description']}")
    print(f"Evidence references: {len(report['evidence_references'])}")
    print(f"Read-only source catalog: {catalog_path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--nexus-url", default="http://127.0.0.1:8019")
    parser.add_argument("--mode", choices=("prepare", "investigate", "all"), default="all")
    options = parser.parse_args()
    catalog_path = options.workdir / "catalog"
    failure_time = None
    job_id = None
    if options.mode in {"prepare", "all"}:
        _, catalog_path, failure_time, job_id = prepare(options.workdir)
    if options.mode in {"investigate", "all"}:
        logs = catalog_path / "logs.jsonl"
        if not logs.is_file():
            parser.error("prepare the processor run first")
        if failure_time is None:
            events = [json.loads(line) for line in logs.read_text(encoding="utf-8").splitlines()]
            failure = next(event for event in events if event["severity"] == "ERROR")
            failure_time = failure["timestamp"]
            job_id = failure["correlations"]["job"]
        investigate(options.nexus_url, catalog_path, failure_time, job_id)


if __name__ == "__main__":
    main()
