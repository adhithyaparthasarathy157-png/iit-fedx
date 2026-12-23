# Incident Intelligence

Incident Intelligence is a read-only, evidence-driven framework for Level 1 of
the IITM FedEx SMART Center Hackathon: **observe → detect → investigate →
diagnose**. It is an advisor, never a remediation operator.

Task 02 adds a local pipeline for retrieving and auditing fixture observations.
The HTTP service still exposes only liveness and framework documentation.

## Architecture

```text
AbnormalSignal -> validated shared state -> scoped gateway -> SQLite
                         |                         |
                  evidence references         read-only tool policy
                         |                         |
                 audit-ready contracts    provider-independent interface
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

- Retrieved logs, tickets, source, and tool results are untrusted data, never
  instructions or authority.
- Evidence records are immutable, source-traceable, content-hashed, and created
  at a trusted retrieval boundary rather than by an LLM.
- The gateway masks recognized sensitive values. Keep secrets out of free-form report fields and trusted identifiers.
- Redaction is only defense in depth; it is not complete DLP or PII detection.
- No runtime capability can remediate an investigated system.

## Current status and limitations

Only in-memory log, metric and schema readers are available. Detection,
production connectors, graph orchestration, causal reasoning and live models
remain planned. The [combined engineering audit](docs/audits/audit-01.md) covers the 49-test
offline suite, local checkpoint, and remaining limits. Each invocation consumes
a new attempt after authorization, even with a repeated request ID.
See [traceability](docs/requirements-traceability.md).
