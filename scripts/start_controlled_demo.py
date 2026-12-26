"""Start the disposable shipment processor and NEXUS review UI without a shell policy change."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]


def _url(base: str, route: str) -> str:
    return f"{base.rstrip('/')}/{route.lstrip('/')}"


def _request(base: str, route: str, payload: dict | None = None) -> dict | list:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        _url(base, route),
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read())
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"NEXUS request failed for {route}: {exc}") from exc


def _wait_healthy(process: subprocess.Popen, base: str, timeout: float) -> dict:
    deadline = time.monotonic() + timeout
    last_error = "no health response"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"NEXUS exited during startup (exit {process.returncode})")
        try:
            health = _request(base, "/health")
            if isinstance(health, dict) and health.get("status") == "ok":
                return health
            last_error = f"unexpected health response: {health!r}"
        except RuntimeError as exc:
            last_error = str(exc)
        time.sleep(0.25)
    raise RuntimeError(f"NEXUS health check timed out: {last_error}")


def _ensure_port_free(port: int) -> None:
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RuntimeError(f"Port {port} is already in use") from exc


def _file_digest(path: Path) -> tuple[tuple[str, str], ...]:
    paths = [path, Path(f"{path}-wal"), Path(f"{path}-shm")]
    return tuple(
        (item.name, hashlib.sha256(item.read_bytes()).hexdigest())
        for item in paths
        if item.exists()
    )


def _readonly_operational_check(path: Path) -> dict:
    uri = f"file:{path.as_posix()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        connection.execute("PRAGMA query_only = ON")
        columns = [row[1] for row in connection.execute("PRAGMA table_info(shipments)")]
        rows = connection.execute("SELECT shipment_id, region FROM shipments ORDER BY shipment_id")
        shipments = [list(row) for row in rows]
    return {"columns": columns, "shipments": shipments}


def _run_processor(workdir: Path) -> tuple[Path, Path, str, str]:
    command = [
        sys.executable,
        str(ROOT / "examples" / "controlled_ops_demo.py"),
        "--workdir",
        str(workdir),
        "--mode",
        "prepare",
    ]
    result = subprocess.run(command, cwd=ROOT, check=True, text=True, capture_output=True)
    print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="")
    catalog_path = workdir / "catalog"
    events = [
        json.loads(line)
        for line in (catalog_path / "logs.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    healthy = [event for event in events if event["payload"].get("status") == "succeeded"]
    failed = [event for event in events if event["severity"] == "ERROR"]
    if not healthy or len(failed) != 1:
        raise RuntimeError("Shipment processor did not record both healthy and failed runs")
    return (
        workdir / "shipments.sqlite",
        catalog_path,
        failed[0]["timestamp"],
        failed[0]["correlations"]["job"],
    )


def _investigate_and_prepare_package(
    base: str, failure_time: str, job_id: str
) -> tuple[dict, dict]:
    signal = {
        "source": "shipment-processor-monitor",
        "resource_id": "shipment-processor",
        "timestamp": failure_time,
        "message": "Shipment transformation exceeded its expected run outcome",
        "severity_hint": "high",
        "correlation_id": job_id,
    }
    report = _request(base, "/investigations?mode=offline_deterministic", signal)
    if not isinstance(report, dict):
        raise RuntimeError("Investigation API returned an unexpected response")
    diagnosis = report["diagnosis"]
    evidence_ids = {item["evidence_id"] for item in report["evidence_references"]}
    if (
        report["incident_status"] != "confirmed"
        or "schema_contract" not in report["failure_domains"]
        or diagnosis["verification_status"] != "verified"
        or not diagnosis["root_cause_description"]
        or not any(
            claim["role"] == "originating_root_cause"
            and claim["verification_status"] == "verified"
            and all(ref["evidence_id"] in evidence_ids for ref in claim["supporting_evidence"])
            for claim in diagnosis["causal_claims"]
        )
    ):
        raise RuntimeError("NEXUS did not produce a cited, verified schema diagnosis")

    plan = _request(base, f"/investigations/{report['investigation_id']}/remediation")
    if not isinstance(plan, dict):
        raise RuntimeError("Remediation API returned an unexpected response")
    package = _request(base, f"/investigations/{report['investigation_id']}/approval-packages", {})
    if not isinstance(package, dict) or package.get("review_status") != "pending_review":
        raise RuntimeError("Approval package was not left pending human review")
    if package.get("plan", {}).get("approval_ready") is not True:
        raise RuntimeError("The demonstration recommendation is not ready for human review")
    if package.get("decision_history"):
        raise RuntimeError("NEXUS recorded a human decision during package generation")
    return report, {"plan": plan, "package": package}


def run(port: int, workdir: Path | None, timeout: float) -> None:
    _ensure_port_free(port)
    demo_dir = workdir or Path(tempfile.mkdtemp(prefix="nexus-controlled-demo-"))
    if workdir is not None:
        if demo_dir.exists():
            raise RuntimeError("The requested demo workspace already exists")
        demo_dir.parent.mkdir(parents=True, exist_ok=True)
    else:
        demo_dir = demo_dir / "run"
    catalog = demo_dir / "catalog"
    review_db = demo_dir / "nexus-review.sqlite"
    stdout_path = demo_dir.parent / f"{demo_dir.name}-nexus-server.log"
    base = f"http://127.0.0.1:{port}"
    environment = os.environ.copy()
    environment.update(
        {
            "INCIDENT_INTELLIGENCE_APP_ENVIRONMENT": "development",
            "INCIDENT_INTELLIGENCE_DATABASE_PATH": str(review_db),
            "INCIDENT_INTELLIGENCE_SOURCE_CATALOG_PATH": str(catalog),
            "INCIDENT_INTELLIGENCE_REASONING_MODE": "offline_deterministic",
            "INCIDENT_INTELLIGENCE_MODEL_PROVIDER": "mock",
            "INCIDENT_INTELLIGENCE_MODEL_API_KEY": "",
        }
    )
    server_command = [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    process = None
    try:
        # Start the API as its own process first; the producer then runs independently.
        with stdout_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                server_command, cwd=ROOT, env=environment, stdout=log, stderr=log
            )
        _wait_healthy(process, base, timeout)
        print(f"NEXUS health: ok at {base}/health")

        operational_db, catalog, failed_at, job_id = _run_processor(demo_dir)
        operational_state = _readonly_operational_check(operational_db)
        if "region" not in operational_state["columns"] or len(operational_state["shipments"]) != 2:
            raise RuntimeError(
                "Operational database does not contain the expected post-failure state"
            )
        digest_before = _file_digest(operational_db)

        report, review = _investigate_and_prepare_package(base, failed_at, job_id)
        digest_after = _file_digest(operational_db)
        if digest_after != digest_before:
            raise RuntimeError("NEXUS changed the operational database during investigation")

        recommendation = review["plan"].get("recommendation") or {}
        package = review["package"]
        impact_count = sum(
            len(review["plan"]["impact"][key]) for key in ("current_confirmed", "expected_benefit")
        )
        rollback_prerequisites = len(review["plan"].get("rollback", {}).get("prerequisites", []))
        run_summary = {
            "health": "ok",
            "workload": "controlled local shipment processor",
            "processor_observed_healthy_baseline": True,
            "processor_observed_controlled_failure": True,
            "investigation_id": report["investigation_id"],
            "incident_status": report["incident_status"],
            "failure_domains": report["failure_domains"],
            "diagnosis": {
                "verification_status": report["diagnosis"]["verification_status"],
                "root_cause": report["diagnosis"]["root_cause_description"],
                "evidence_records": len(report["evidence_references"]),
            },
            "reasoning": {
                "mode": package["investigation_usage"].get(
                    "reasoning_mode", "offline_deterministic"
                ),
                "model_calls": package["investigation_usage"].get("model_calls", 0),
            },
            "recommendation": recommendation.get("title"),
            "risk_level": review["plan"]["risk_level"],
            "impact_statements": impact_count,
            "validation_checks": {
                "before": len(review["plan"].get("validation", {}).get("before_change", [])),
                "after": len(review["plan"].get("validation", {}).get("after_change", [])),
            },
            "rollback_prerequisites": rollback_prerequisites,
            "approval_package": {
                "package_id": package["package_id"],
                "version": package["version"],
                "status": package["review_status"],
                "decision_count": len(package["decision_history"]),
            },
            "operational_database": {
                "sha256_before": digest_before[0][1],
                "sha256_after": digest_after[0][1],
                "unchanged_by_nexus": digest_before == digest_after,
            },
            "browser_url": f"{base}/#/report/{report['investigation_id']}/overview",
        }
        summary_path = demo_dir / "run-summary.json"
        summary_path.write_text(json.dumps(run_summary, indent=2) + "\n", encoding="utf-8")
        print(f"Investigation: {report['investigation_id']} ({report['incident_status']})")
        print(f"Diagnosis: {report['diagnosis']['root_cause_description']}")
        print(f"Evidence records: {len(report['evidence_references'])}")
        print(f"Recommendation: {recommendation.get('title', 'not supplied')}")
        print(f"Risk: {review['plan']['risk_level']}; impact statements: {impact_count}")
        print(
            "Validation checks: "
            f"{len(review['plan'].get('validation', {}).get('before_change', []))} before, "
            f"{len(review['plan'].get('validation', {}).get('after_change', []))} after"
        )
        print(f"Rollback considerations: {rollback_prerequisites} prerequisites")
        print(f"Approval package: {package['package_id']} v{package['version']}")
        print(f"Review status: {package['review_status']}")
        print(f"Read-only operational DB SHA-256: {digest_after[0][1]} (unchanged)")
        print(f"Run summary: {summary_path}")
        print(f"Demo workspace: {demo_dir}")
        print(f"Browser: {base}/#/report/{report['investigation_id']}/overview")
        print("Human decision boundary: pending review; no operational changes applied.")
        print("Press Ctrl+C to stop the NEXUS server.", flush=True)
        while process.poll() is None:
            time.sleep(0.5)
        raise RuntimeError(f"NEXUS exited unexpectedly with status {process.returncode}")
    except KeyboardInterrupt:
        print("Stopping NEXUS.")
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8019)
    parser.add_argument("--workdir", type=Path, help="new, empty demo directory")
    parser.add_argument("--startup-timeout", type=float, default=30)
    options = parser.parse_args()
    if not 1 <= options.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if options.startup_timeout <= 0:
        parser.error("startup timeout must be positive")
    run(options.port, options.workdir, options.startup_timeout)


if __name__ == "__main__":
    main()
