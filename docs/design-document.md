# NEXUS — Level 1 and Level 2 system design

## Problem and solution

An alert reports an effect, which may be downstream of the initiating fault. NEXUS is a local, read-only investigation console that validates one signal, retrieves authorized evidence, assesses incident status and severity, ranks explanations, verifies causal claims against retrieved records, and exposes uncertainty. Operators can use synthetic examples, upload exported evidence or opt in to one administrator-configured local log file.

## Architecture

```mermaid
flowchart LR
  UI[React console] --> API[FastAPI and typed contracts]
  API --> App[Investigation application]
  App --> Gateway[Read-only Gateway]
  Gateway --> Catalog[Authorized local catalog]
  Gateway --> Upload[Isolated uploaded evidence]
  Gateway --> Live[Configured local log reader]
  App --> Store[(SQLite evidence and trace)]
  App --> Verify[Assessment and causal replay]
  Store --> Verify
  Verify --> Report[JSON, Markdown and print views]
  Report --> UI
```

The existing controller and tool contracts serve demo, upload and live-file paths. Each uploaded run registers request-local scoped readers. The local log connector accepts a server setting, reads a bounded tail and reopens the path on each poll to tolerate replacement/rotation. Browser requests cannot provide a filesystem path. SQLite stores sanitized observations, reports and tool records. The optional structured provider remains a separate configured mode; this project change does not configure or invoke a genuine model.

## Investigation workflow

```mermaid
sequenceDiagram
  participant O as Operator or alert
  participant A as API and intake
  participant C as Controller
  participant G as Read-only Gateway
  participant V as Verifier
  O->>A: Signal and optional evidence
  A->>A: Validate, bound, normalize and sanitize
  A->>C: Signal with isolated authorized scope
  C->>G: Select typed evidence reads
  G-->>C: Retrieved records and tool results
  C->>C: Assess, form hypotheses and plan bounded follow-ups
  C-->>A: Persist hypothesis evaluations, revisions and read steps
  C->>V: Candidate diagnosis and citations
  V->>V: Recheck evidence identity, scope, causal links and uncertainty
  V-->>A: Persist report and recorded trace
  A-->>O: Report, evidence and replay
```

The report distinguishes verified origin, immediate failure, possible impact, false alarm and inconclusive outcome. Investigation replay uses actual stored events and decisions. A displayed stage is not fabricated live progress. Automatic monitoring is opt-in and uses conservative error-word matching plus bounded duplicate suppression.

## Evidence provenance and read-only enforcement

Upload normalization supports JSON objects/arrays, JSONL, CSV and text. Category and canonical fields can be selected manually. Records preserve sanitized filename, category, record number, event time and stable evidence identity. Per-file and total byte, record and processing limits bound ingestion. Masking occurs before evidence persistence. Uploaded data is treated as data and never executed; it cannot register a tool or alter another investigation. Reader operations use the existing typed schemas and scoped Gateway; no source mutation tool is registered.

Live file settings pair an explicit file path with an authorized resource name. The source is only read. Uploads may describe external systems, but are not a credentialed integration to those systems. The synthetic producer is a separate CLI that writes only to its explicit demo output file.

## Causal verification, uncertainty and security

Assessment validates evidence against the call that retrieved it. Causal claims must cite records in the current investigation and pass existing application verification. Time proximity alone does not establish causation. Missing, delayed, unavailable and contradictory observations remain explicit gaps. Confidence is ordinal, not a calibrated probability. Hypothesis evaluations and no-candidate outcomes are persisted with plan identity and evidence references for replay. The latest unchanged-label 16-case unfamiliar set scored 14/16 on detection, 15/16 exact domains, 11/12 primary hypotheses, 2/2 roots and 9/11 verified links. Five cases generated eight adaptive follow-up reads; seven steps returned evidence. Twenty-four hypothesis lifecycle events were persisted. The run made zero model calls. The set is visible and synthetic, not blind or organizer-held.

Inputs are bounded, schema-checked, sanitized and authorization-scoped. Error responses do not echo submitted content. No credentials are read or changed. The current connector is a local file, not GCP, OpenTelemetry or production streaming. Regex-style masking has limits; do not upload credentials or personal data. Authentication and multi-tenant access control are outside this local demo.

## Evaluation and limitations

Run `uv run --locked python -m evaluation.phase4_benchmark` for the separate synthetic set. Its answer key is read after each runtime execution, but the visible developer-authored cases do not prove hidden generalization. Detailed scores and historical results are in [evaluation notes](evaluation.md). Tests, startup and current sample artifacts are listed in the [submission checklist](submission/submission-checklist.md).

## Level 2 recommendation and human review

```mermaid
flowchart LR
  Report[Verified Level 1 report] --> Plan[Evidence-bound recommendation]
  Plan --> Risk[Risk, impact, validation and rollback]
  Risk --> Gate[Readiness and safety checks]
  Gate --> Package[Immutable package version]
  Package --> Human[Human decision]
  Human --> Stop[Workflow stops]
  Human -. decision and replay only .-> Store[(SQLite review history)]
```

The deterministic Level 2 planner requires a verified originating cause for a
corrective recommendation. It distinguishes originating and affected resources,
uses evidence-linked current/proposed state, and leaves unsupported values
unknown. A single backend readiness assessment controls package status and
approval permissions. SQLite records versioned packages and reviewer decisions
atomically; stale or duplicate decisions are rejected. Revision feedback can
create a new snapshot while preserving its prior version. Review and replay
cannot invoke an operational tool. The controlled local demo uses a separate
synthetic producer and an authorized read-only catalog to supply actual local
execution logs and schema observations.
