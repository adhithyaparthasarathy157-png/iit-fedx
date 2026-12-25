"""Run an independent local shipment processor and ask NEXUS to inspect its logs."""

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


def prepare(root: Path) -> tuple[Path, Path, str]:
    root.mkdir(parents=True, exist_ok=False)
    db_path = root / "shipments.sqlite"
    log_path = root / "processor.jsonl"
    log_path.write_text("", encoding="utf-8")
    job_id = f"shipment-job-{uuid4().hex[:8]}"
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
        result = connection.execute(
            "SELECT shipment_id, zone FROM shipments ORDER BY shipment_id"
        ).fetchall()
        _append(
            log_path,
            {
                "timestamp": _stamp(before),
                "resource": "shipment-processor",
                "severity": "INFO",
                "message": f"Shipment transformation completed with {len(result)} rows",
                "error_code": "SHIPMENT_TRANSFORM",
                "correlations": {"job": job_id},
                "payload": {"run_id": f"{job_id}-initial", "status": "succeeded"},
            },
        )

        failed_at = datetime.now(UTC) - timedelta(seconds=8)
        connection.execute("ALTER TABLE shipments RENAME COLUMN zone TO region")
        connection.commit()
        try:
            connection.execute(
                "SELECT shipment_id, zone FROM shipments ORDER BY shipment_id"
            ).fetchall()
        except sqlite3.OperationalError as exc:
            message = f"Shipment transformation failed: {exc}"
            _append(
                log_path,
                {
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

        recovered_at = datetime.now(UTC) - timedelta(seconds=2)
        connection.execute("ALTER TABLE shipments RENAME COLUMN region TO zone")
        connection.commit()
        result = connection.execute(
            "SELECT shipment_id, zone FROM shipments ORDER BY shipment_id"
        ).fetchall()
        _append(
            log_path,
            {
                "timestamp": _stamp(recovered_at),
                "resource": "shipment-processor",
                "severity": "INFO",
                "message": f"Shipment transformation recovered with {len(result)} rows",
                "error_code": "SHIPMENT_TRANSFORM",
                "correlations": {"job": job_id},
                "payload": {
                    "run_id": f"{job_id}-recovered",
                    "status": "succeeded",
                    "recovered": True,
                },
            },
        )
    finally:
        connection.close()
    print(f"Controlled processor database: {db_path}")
    print(f"Actual execution telemetry: {log_path}")
    print("Executed success -> SQLite schema failure -> repaired success")
    return db_path, log_path, _stamp(failed_at)


def investigate(base_url: str, log_path: Path, failure_time: str) -> dict:
    payload = {
        "source": "shipment-processor-monitor",
        "resource_id": "shipment-processor",
        "timestamp": failure_time,
        "message": "Shipment transformation exceeded its expected run outcome",
        "severity_hint": "high",
        "correlation_id": "shipment-demo",
    }
    request = Request(
        f"{base_url.rstrip('/')}/live/investigations?mode=offline_deterministic",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            report = json.loads(response.read())
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"NEXUS live investigation request failed: {exc}") from exc
    assessment = report["assessment"]
    diagnosis = report["diagnosis"]
    cited = {item["evidence_id"] for item in report["evidence_references"]}
    failure_evidence = [
        finding
        for finding in assessment["findings"]
        if "schema contract failure" in finding["symptom"].casefold()
    ]
    recovery_evidence = [
        finding for finding in assessment["findings"] if "recovery" in finding["symptom"].casefold()
    ]
    assert report["incident_status"] == "confirmed", report["incident_status"]
    assert "schema_contract" in report["failure_domains"], report["failure_domains"]
    assert failure_evidence and recovery_evidence, assessment["findings"]
    assert all(
        set(finding["evidence_ids"]) <= cited for finding in failure_evidence + recovery_evidence
    )
    assert diagnosis["root_cause_description"] is None, (
        "Log-only source must not invent schema history"
    )
    print(f"NEXUS investigation: {report['investigation_id']}")
    print(
        f"Outcome: {report['incident_status']} / {report['severity']} / "
        f"{report['failure_domains']} ({report['completion_status']})"
    )
    print(f"Verified failure evidence: {len(failure_evidence)} finding(s)")
    print(f"Recovery counterevidence: {len(recovery_evidence)} finding(s)")
    print("Root cause: appropriately unresolved; the authorized live source is log-only")
    print(f"Evidence references: {len(report['evidence_references'])}")
    print(f"Live source file read: {log_path}")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--nexus-url", default="http://127.0.0.1:8019")
    parser.add_argument("--mode", choices=("prepare", "investigate", "all"), default="all")
    options = parser.parse_args()
    log_path = options.workdir / "processor.jsonl"
    failure_time = None
    if options.mode in {"prepare", "all"}:
        _, log_path, failure_time = prepare(options.workdir)
    if options.mode in {"investigate", "all"}:
        if not log_path.is_file():
            parser.error("prepare the processor run first")
        if failure_time is None:
            events = [
                json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()
            ]
            failure_time = next(
                event["timestamp"] for event in events if event["severity"] == "ERROR"
            )
        investigate(options.nexus_url, log_path, failure_time)


if __name__ == "__main__":
    main()
