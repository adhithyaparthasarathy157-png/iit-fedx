# NEXUS · Incident Intelligence Platform

A local, read-only investigation and human review console for Levels 1 and 2 of
the IITM FedEx SMART Center Hackathon. Start with one alert, inspect what the
system read, review evidence-backed causes and evaluate an advisory corrective
proposal before making a human decision.

## Launch on Windows

From the repository root with **uv**, **Python 3.11 or 3.12**, and **Node.js 24
with npm** available, run this in PowerShell.

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

The process-scoped flag leaves PowerShell policy unchanged. The launcher checks
the port, syncs the locked environment, installs locked frontend dependencies
on first use or lock change, builds the console and serves everything on one
loopback port. Initial dependency downloads need network access. Wait for
Uvicorn startup, then open the [dashboard](http://127.0.0.1:8000/),
[new investigation](http://127.0.0.1:8000/#/new) or [API docs](http://127.0.0.1:8000/docs).
Stop with Ctrl+C. Append `-Port 8001` if needed. Docker is optional.
`docker compose up --build` uses the same UI and a named data volume.
Production mode disables Swagger UI. Use `/openapi.json` there.

![NEXUS dashboard showing five synthetic investigations](docs/submission/screenshots/dashboard.png)

## Explore an investigation

Choose **New investigation** and keep **Offline deterministic** selected.
The cards select synthetic observations. Each run starts from the same probe.
No expected answers go to the planner. **Custom investigation** accepts one
signal and optional JSON, JSONL, CSV or plain-text evidence files. Map fields
when automatic detection is ambiguous, preview accepted and rejected rows,
then run against that upload only. A downloadable CSV template is available.
Never upload credentials or other secrets.

| Demo | What to inspect |
| --- | --- |
| Shipment transformation | Compare the column error with successive schema revisions |
| Pipeline interruption | Separate the blocked task from possible downstream impact |
| Service access | Inspect the masked denial and the unresolved initiating cause |
| Availability alert | Follow the healthy counterevidence |
| Quiet telemetry | Read the information gaps before interpreting confidence |

Use the report tabs for evidence, replay, dependency graph, hypotheses and
tool decisions. Click a citation for the sanitized observation. **Export**
offers JSON, Markdown and browser printing. History uses the server's SQLite
database. Share a report file with a reviewer who lacks that database.

Open **Remediation and review** on an eligible report to inspect the
recommendation, risk and impact, validation and rollback considerations, and
versioned approval package. NEXUS records a reviewer decision but provides no
operational remediation, deployment or rollback endpoint. The [controlled
local operations demo](examples/controlled-ops-demo.md) exercises a disposable
shipment processor and a scoped read-only catalog using observed logs and
schema history; it is not a production integration. From the repository root,
start the portable controlled demo from any shell with:

```sh
uv run --locked python scripts/start_controlled_demo.py
```

The launcher is a Python program and works from PowerShell, Command Prompt,
or another shell without changing shell policy. With the project virtual
environment already installed, this direct Windows command is equivalent:

```powershell
.\.venv\Scripts\python.exe .\scripts\start_controlled_demo.py
```

The launcher starts NEXUS on loopback port 8019, runs the shipment processor
separately, records its successful baseline and controlled SQLite failure,
then submits a signal and prepares a pending human review package. It prints
the investigation URL and verifies the operational database SHA-256 did not
change through investigation and package generation. Open that URL and stop
the server with Ctrl+C. Use `--port 8021` to choose another port.

```mermaid
flowchart LR
 UI[React console] --> API[FastAPI]
 API --> C[Investigation controller]
 C --> G[Read-only gateway]
 G --> A[Authorized adapters]
 G --> S[(SQLite evidence)]
 C <--> P[Optional structured advisor]
 C --> V[Diagnosis and replay checks]
 S --> V
 V --> R[Stored report]
 R --> UI
```

The React client uses TypeScript, Vite, React Router, Lucide and React Flow.
Local CSS renders charts from history. FastAPI owns all decisions and serves the
build after the API routes. Synchronous requests show elapsed time. Timeline
and trace are replayed from recorded events. No remediation endpoints exist.

## Review and reproduce

- [Design document](docs/design-document.md), [four-page PDF](docs/submission/design-document.pdf) and [editable HTML](docs/submission/design-document.html)
- [Three-minute controlled demo](docs/submission/live-demo-three-minute.md), [usage and attribution](docs/usage-declaration.md), [12-slide presentation source](docs/submission/presentation-source.md) and [examination checklist](docs/submission/submission-checklist.md)
- [Controlled operations demo](examples/controlled-ops-demo.md), [sample Level 2 JSON package](docs/submission/sample-reports/controlled-ops-level2.json) and [human-readable package](docs/submission/sample-reports/controlled-ops-level2.md)
- [Screenshots](docs/submission/screenshots/), [sample reports](docs/submission/sample-reports/) and [tool traces](docs/submission/investigation-traces/)
- [Evaluation](docs/evaluation.md) records historical results and the separate 16-case unfamiliar-evidence run. The latest unchanged-label result scored 14/16 on detection, 15/16 exact domains, 2/2 expected roots, recorded eight bounded controller follow-up steps and persisted 24 hypothesis lifecycle events; it is visible synthetic data, not an organizer-held set. The competition runner made zero model calls.

`app/` contains the API, adapters, gateway, controller, persistence, diagnosis,
recommendation and approval workflow.
`frontend/src/` holds the console and `frontend/tests/` the browser journeys.
`evaluation/` holds offline datasets and scorers. `tests/` covers Python.
`scripts/` contains the launcher. `docs/` records design, limitations and audits.

After setup, run the browser suite with Chrome installed. Use a **separate
PowerShell window** to launch the test instance with default catalog and no
provider configuration. This keeps new sample records out of the main database.

```powershell
$env:INCIDENT_INTELLIGENCE_DATABASE_PATH = Join-Path $env:TEMP ("nexus-" + [guid]::NewGuid() + ".db")
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1 -Port 8019
```

In another window from the repository root, run the following. Stop the
test instance after the suite. To regenerate submission evidence, replace
`npm.cmd test` with `npm.cmd test -- --capture` on a fresh empty test database.
Capture overwrites the local samples and screenshots. Review them before sharing.

```powershell
Set-Location frontend
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
npm.cmd test
```

## Backend checks and CLI demonstrations

Requires Python 3.11 or 3.12 and `uv`.

```powershell
uv sync --locked
uv run --locked pytest -ra
uv run --locked ruff check .
uv run --locked ruff format --check .
```

The five synthetic scenarios use the same application and Gateway.

```powershell
uv run --locked python -m app.demo_level1
uv run --locked python -m app.demo_level1 --case upstream
uv run --locked python -m app.demo_level1 --case permission
uv run --locked python -m app.demo_level1 --case false-alarm
uv run --locked python -m app.demo_level1 --case insufficient
uv run --locked python -m app.demo_level1 --mode simulated_ai --case schema
uv run --locked python -m app.demo_level1 --case schema --json examples/sample-level1-report.json
```

The default mode is offline deterministic and needs no key or network access.
`simulated_ai` is a local simulation. `ai_assisted` uses the configured
OpenAI-compatible provider when credentials and endpoint settings are present.
The offline benchmark remains at zero model calls. Two synthetic no-evidence
smoke runs completed through the service and HTTP API with Gemini 3.5 Flash-Lite:
one call each, totaling 1,934 provider-reported tokens. Both remained
inconclusive as expected. These runs verify integration and accounting, not
diagnostic accuracy. A separate schema-case live response proposed an
out-of-scope hypothesis; the controller rejected it and stopped without
committing that model proposal.

The [sample report](examples/sample-level1-report.json) includes the sanitized
signal, observations by ID, controller decisions, confidence and usage.
Run `uv run --locked python -m app.demo_live_service` for an actual loopback
HTTP read of synthetic scheduler events. Both demonstrations use temporary stores.

## Local evidence intake

Uploaded evidence is validated, bounded, sanitized and scoped to the submitted
investigation. Supported exports are JSON arrays/objects, JSONL, CSV and
plain-text logs. Intake does not connect to a cloud account or grant NEXUS
source-system credentials. An administrator may configure one local JSONL,
`.log` or `.txt` file as a read-only live source. Set both variables before
launching the server:

```powershell
$env:INCIDENT_INTELLIGENCE_LIVE_LOG_PATH = Join-Path $env:TEMP 'nexus-live-demo.jsonl'
$env:INCIDENT_INTELLIGENCE_LIVE_LOG_RESOURCE = 'hub'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start.ps1
```

In a second terminal, an optional producer appends clearly synthetic events:

```powershell
uv run --locked python scripts/live-log-producer.py --output (Join-Path $env:TEMP 'nexus-live-demo.jsonl') --resource hub --interval 5 --count 12
```

The live page is opt-in and reads the configured file; it cannot choose an
arbitrary browser path. Monitoring recognizes a small set of common error
terms and deduplicates matching signals for five minutes within this process.
This is a local-file connector, not a managed GCP, OpenTelemetry or production
streaming integration. Use a fresh disposable database for demonstrations.

On macOS or Linux, start with `./scripts/start.sh`.

## Local API

Start the synthetic backend on loopback.

```powershell
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the local OpenAPI UI. The catalog and
database paths come from server settings. Requests cannot select sources,
queries, providers, or filesystem paths. Submit the following sample signal.

```powershell
$body = @{ source = 'synthetic-monitor'; resource_id = 'transform'; message = 'Rollup failure'; timestamp = '2026-05-04T08:03:00Z' } | ConvertTo-Json
$report = Invoke-RestMethod http://127.0.0.1:8000/investigations -Method Post -ContentType 'application/json' -Body $body
$report.investigation_id
Invoke-RestMethod "http://127.0.0.1:8000/investigations/$($report.investigation_id)"
```

The browser uses `GET /runtime` for catalog resources and provider configuration
status, `GET /investigations` for summaries and `POST /demos/{scenario}` for
persisted synthetic investigations. Both creation routes accept an optional
`mode` query parameter and default to offline execution. Full sanitized detail
is scoped to `GET /investigations/{investigation_id}/evidence/{evidence_id}`.

Other endpoints are `GET /health`, `POST /investigations`,
`GET /investigations/{investigation_id}`,
`GET /investigations/{investigation_id}/evidence`,
`GET /investigations/{investigation_id}/timeline`, and
`GET /investigations/{investigation_id}/trace`. POST runs synchronously. GET returns the terminal checkpoint and report. The evidence view
returns up to 2,000 characters of sanitized content per item with a truncation flag.
The API persists final reports
in local SQLite. Keep this unauthenticated demonstration on loopback.

## Diagnosis and evaluation

The verifier can establish an origin from a removed column and matching
consumer error, a changed setting and explicit rejection, a deployed revision
and regression record, or an upstream outage tied to an affected operation.
Direct logs can establish proximate SQL, authentication,
authorization, API, rate-limit, connectivity, configuration, application-code,
and infrastructure failures. Pipeline, quality, service-health, and metric
observations establish proximate conditions. A blocked task alone does not
establish why its prerequisite failed. Unknown or weakly supported causes stay
unresolved. Model proposals remain provisional until application checks pass.

Run the preserved 24-case benchmark and the separate 18-case Level 1 set.

```powershell
uv run --locked python -m evaluation.benchmark
uv run --locked python -m evaluation.level1_benchmark
```

The expanded set keeps observations separate from expected labels. Its local
deterministic results are in [evaluation notes](docs/evaluation.md). These
synthetic results do not represent external model performance or hidden
hackathon cases.

## Configuration

For optional **AI-assisted** mode, configure the server's
`INCIDENT_INTELLIGENCE_MODEL_PROVIDER=openai_compatible`, corresponding
`MODEL_IDENTIFIER`, `MODEL_BASE_URL` and `MODEL_API_KEY` variables with the
same prefix. Keep keys in a private environment. Restart the launcher.
Review [model safeguards](docs/runtime-ai.md) before selecting this mode.
An enabled selector only confirms configuration. Calls may transmit masked
context and incur fees. **Simulated AI** exercises a local decision policy.

Copy `.env.example` to `.env` only when local overrides are needed. Settings
use the `INCIDENT_INTELLIGENCE_` prefix and are validated by Pydantic Settings.
The example contains no credentials. Use SQLite 3.37+ with Python 3.11 or 3.12.
Pass Settings().database_path to SQLiteStore for an application-owned local file.
Starting the API does not open a database. Use a private directory outside Git
for custom database locations. Redaction always runs in the gateway, including
when the legacy redaction flag is false.

## Local demonstration

Run `uv --cache-dir .uv-cache run --locked python -m app.demo` from this
directory after setup. The demo uses a temporary SQLite file and no network or
credentials. With default limits expect four calls, three facts, three state
references and two occurrences of the masked log. The temporary file is removed
on exit. See [architecture](docs/architecture.md) for limits and trust boundaries.

## Security boundaries

Run the Block A controller demo with synthetic evidence:

```powershell
uv --cache-dir .uv-cache run --locked python -m app.demo_block_a
```

It exercises offline deterministic and simulated AI modes through the same
controller, including paired simulated investigations with the same alert and
different evidence. The local simulated policy is not model intelligence. See
[runtime AI](docs/runtime-ai.md) for genuine provider configuration and limits.

- Retrieved logs, tickets, source, and tool results are untrusted data, never
  instructions or authority.
- Evidence records are immutable, source-traceable, content-hashed, and created
  at a trusted retrieval boundary rather than by an LLM.
- The gateway masks recognized sensitive values. Keep secrets out of free-form report fields and trusted identifiers.
- Redaction is only defense in depth; it is not complete DLP or PII detection.
- No runtime capability can remediate an investigated system.

## Boundaries and limitations

- Evidence reads are restricted to declared local catalog sources and
  authorized resources. Reports replay against persisted call/evidence
  provenance before they are returned.
- Retrieved text is untrusted; recognized sensitive values are masked. This is
  not a complete DLP system.
- No production connector or live operational GCP access was used. The test
  suite and competition benchmark remain offline; the separate Gemini smoke
  test used only synthetic no-evidence input.
- Causal patterns are explicit and conservative. There is no statistical
  confidence calibration, and broader unseen causal mechanisms may remain
  inconclusive.
- Local SQLite persistence and loopback service are not tenant isolation or
  production deployment controls.

See [architecture](docs/architecture.md),
[requirements traceability](docs/requirements-traceability.md),
[readiness](docs/level1-readiness.md), and
[security and reliability](docs/security-reliability.md).

## Task 03 shipment demonstration

From the repository root after setup, run

```powershell
uv --cache-dir .uv-cache --offline run --locked python -m app.demo_adapters
```

The [adapter guide](docs/data-source-adapters.md) describes the trusted
[sample catalog](evaluation/datasets/sample_platform/manifest.json), query
filters and storage limits. The demonstration uses a temporary database,
reads all ten categories and verifies 19 facts across 13 calls. The separate
Task 02 demo remains available as `python -m app.demo`.

## Task 04 incident assessment

```powershell
uv --cache-dir .uv-cache --offline run --locked python -m app.demo_assessment
```

Three isolated investigations demonstrate a pipeline failure, an alert
countered by recovered measurements and insufficient evidence. Evidence
UUIDs change on each run. See the [assessment guide](docs/incident-assessment.md).
See the unified demonstration above for the complete local workflow.

Audit 02 adds provisional failure domains with evidence links. Start with the
[project plan and requirements register](docs/requirements-traceability.md)
and [Audit 02 findings](docs/audits/audit-02.md). Task 06 adds the public
organizer rules to traceability. Detailed scoring and severity rules remain unverified.

## Task 05 competing hypotheses

Run `uv --cache-dir .uv-cache --offline run --locked python -m app.demo_planning`.
The [planning guide](docs/investigation-planning.md) explains the evidence,
alternative explanations, read priorities and stopping rules. Plans are saved
locally. Opening a verified v1, v2 or v3 database upgrades it to v4. Back up
persistent databases before upgrading. The demo uses temporary storage.

## Task 06 adaptive investigation

Run `uv --cache-dir .uv-cache --offline run --locked python -m app.demo_investigation`.
Watch a billing alert lead to a pipeline check, a schema comparison and a
repository read that returns no records. Each new plan depends on the evidence
collected so far. The [controller guide](docs/adaptive-investigation.md)
explains budgets, stop reasons and recovery. The demo uses local exports,
with no cloud, LLM, remediation or root-cause verification.

## Task 07 diagnosis

Run `python -m app.demo_diagnosis` for a structured [diagnosis](docs/diagnosis.md)
with separate event and collection clocks, scoped causal evidence, bounded
dependency impact and explicit abstention where a mechanism is unknown.

## Task 08 evaluation

Run `python -m evaluation.benchmark` for a local, twice-repeated synthetic
benchmark. See [metrics and limitations](docs/evaluation.md) and
[security and reliability](docs/security-reliability.md). The 24 scenarios
include only two verifiable local causes. The expanded benchmark is scored separately.

## Level 2 remediation review

See the [Level 2 workflow guide](docs/level2-implementation.md) for the
evidence-grounded recommendation, risk and rollback assessment, immutable
approval packages, human review, local exports and browser verification steps.
