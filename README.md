# Incident Intelligence

An evidence-grounded, read-only Level 1 incident investigation framework for
the IITM FedEx SMART Center Hackathon. A single abnormal signal drives bounded
evidence discovery, incident assessment, competing hypotheses, adaptive reads,
timeline and dependency reconstruction, causal diagnosis, and a replay-verified
incident report. It has no remediation tools.

## Run locally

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
No genuine external model call was made for this checkpoint.

The [sample report](examples/sample-level1-report.json) includes the sanitized
signal, observations by ID, controller decisions, confidence and usage.
Run `uv run --locked python -m app.demo_live_service` for an actual loopback
HTTP read of synthetic scheduler events. Both demonstrations use temporary stores.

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

Endpoints are `GET /health`, `POST /investigations`,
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
- No production connector, live GCP access, paid model request, or genuine
  external provider run was used in verification.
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
