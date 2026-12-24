# Incident Intelligence

Level 1 incident investigation framework. The verified offline foundation,
evidence gateway, assessment, planning, recovery and diagnosis demonstrations
remain available. The single-signal autonomous source selection demo is
`uv run --locked python -m app.demo_autonomous`; it uses synthetic catalog
files and deterministic rules. The live loopback HTTP demo is
`uv run --locked python -m app.demo_live_service`; it exposes only synthetic
pipeline events over GET and reads them through the Gateway. See
[Level 1 readiness](docs/level1-readiness.md) for current limits.

Incident Intelligence is a read-only, evidence-driven framework for Level 1 of
the IITM FedEx SMART Center Hackathon: **observe → detect → investigate →
diagnose**. It is an advisor, never a remediation operator.

The current local checkpoint includes offline data adapters, investigation
planning and recovery, plus Block A runtime reasoning integration. The HTTP
service still exposes only liveness and framework documentation.

## Architecture

```text
AbnormalSignal -> validated shared state -> scoped gateway -> SQLite
                         |                         |
             evidence-aware context      read-only tool policy
                         |                         |
          structured provider advice -> bounded controller -> Gateway reads
```

The runtime agent is deliberately distinct from the development environment:
the runtime tool policy permits only declared reads of logs, metrics, traces,
tickets, source, and metadata. It rejects mutation, shell/Python execution,
unrestricted network access, and writes to cloud, databases, filesystems, or
investigated repositories.

## Prerequisites

- CPython 3.11 (the requested 3.12 was unavailable in the verified environment)
- [uv](https://docs.astral.sh/uv/)
- Docker Compose is optional. Its configuration passed validation. Container startup remains unverified.

## Setup and verification

From this project directory:

```powershell
uv --cache-dir .uv-cache sync --locked --all-groups --python 3.11
uv run pytest
uv run ruff check .
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The service starts without cloud credentials or an API key. Check it with:

```powershell
Invoke-WebRequest http://127.0.0.1:8000/health | Select-Object -Expand Content
```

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

## Current status and limitations

The original in-memory readers and manifest-backed offline readers coexist.
Task 04 assesses offline observations. The configured model provider now
connects to the actual investigation controller; model output remains
provisional and reads pass through the Gateway. Only mock/injected providers
were tested. Production connectors, generalized causal verification, blind
evaluation and external model execution remain incomplete. Each tool
invocation consumes a new attempt after authorization, even with a repeated
request ID.
See [traceability](docs/requirements-traceability.md).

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
Level 1 investigation remains incomplete.

Audit 02 adds provisional failure domains with evidence links. Start with the
[project plan and requirements register](docs/requirements-traceability.md)
and [Audit 02 findings](docs/audits/audit-02.md). Task 06 adds the public
organizer rules to traceability. Detailed scoring and severity rules remain unverified.

## Task 05 competing hypotheses

Run `uv --cache-dir .uv-cache --offline run --locked python -m app.demo_planning`.
The [planning guide](docs/investigation-planning.md) explains the evidence,
alternative explanations, read priorities and stopping rules. Plans are saved
locally. Opening a verified v1 or v2 database upgrades it to v3. Back up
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
include only two verifiable local causes. Audit 03 remains pending.
