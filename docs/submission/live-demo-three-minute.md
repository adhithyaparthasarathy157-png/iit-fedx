# NEXUS three minute live demonstration

## Start

From the repository root, run the portable Python launcher with Python 3.11 or
3.12. It needs no runtime credentials and does not require a PowerShell
execution-policy change.

```sh
uv run --locked python scripts/start_controlled_demo.py
```

With the repository virtual environment installed, run the same launcher
directly in Windows PowerShell or Command Prompt:

```powershell
.\.venv\Scripts\python.exe .\scripts\start_controlled_demo.py
```

The launcher starts NEXUS at `http://127.0.0.1:8019/`. It starts the shipment
processor in a separate process with a new disposable operational database,
observes a healthy run and a controlled schema failure, ingests a signal,
investigates through the scoped read-only catalog, and explicitly prepares a
pending approval package. It prints the investigation URL and compares the
operational database hash before and after NEXUS investigation and package
generation. The launcher stays running until Ctrl+C.

Use `uv run --locked python scripts/start_controlled_demo.py --port 8021` when
port 8019 is occupied. The launcher fails clearly if the requested port is
already in use.

## Three minute script

| Time | Screen and spoken explanation |
| --- | --- |
| 0:00–0:25 | Start the launcher. “This is a controlled local shipment workload. NEXUS did not introduce the failure. It can read the generated catalog but cannot write to the operational database.” Point to the health check and the separate operational and review database paths. |
| 0:25–0:55 | Open the printed investigation URL. “The processor completed a healthy run. It then observed a schema revision and its SQLite query failed because `zone` was no longer present.” Show the confirmed incident, verified root cause, confidence rationale, and evidence references. |
| 0:55–1:25 | Open **Timeline**. “The source event times show the schema with `zone`, the later revision without it, and then the failed consumer query.” Open one schema citation and the error citation. |
| 1:25–1:55 | Open **Evidence** and **Investigation activity**. “This diagnosis uses persisted read observations. The run used deterministic reasoning and made zero model calls.” Show recorded tool calls and the stop reason. |
| 1:55–2:25 | Open **Remediation and review**. “The recommendation targets `landing.shipments`. The package includes the verified problem, observed current state, proposed state, evidence, risk, impact, validation checks, and rollback considerations.” |
| 2:25–2:50 | Show the package in **Pending review**. “Package generation is an explicit human-facing step. There is no decision history. Approval only records a human decision. It does not apply the recommendation.” Leave the review buttons untouched. |
| 2:50–3:00 | Return to the launcher output. “The operational database hash is unchanged. NEXUS stops at pending human review. This is synthetic local telemetry, not a production integration.” |

## Expected result and evidence

The run should report health `ok`, a confirmed schema-contract diagnosis, a
verified root cause with evidence references, a recommendation, risk and
impact details, validation and rollback items, and an approval package with
status `pending_review` and no decision history. It should print the
operational database SHA-256 as unchanged. Stop the server with Ctrl+C after
the judge has inspected the browser.

The operational processor owns its own disposable test conditions. NEXUS only
reads its generated catalog and persists investigation and review records in a
separate SQLite database. This local controlled workload is synthetic. It is
not a production data integration. The verified run used deterministic
reasoning and zero model calls.

If the browser is unavailable, distinguish the actual live launcher output
from previously captured screenshots or reports. Do not describe prior
artifacts as current live results.
