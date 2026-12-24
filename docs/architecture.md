# Architecture

## Scope

The Level 1 workflow provides scoped retrieval, assessment, planning and
adaptive execution. One synchronous controller owns the loop. A bounded
first-collection helper selects operations from the trusted source catalog
when a new investigation has no evidence. The API, CLI, expanded benchmark and loopback demo use
`investigate_incident(signal, configuration)` in `app/workflow/application.py`.
The controller can call the configured provider. The Gateway checks each
read. The caller sets the authorized catalog and budget. The local API
evaluates a 15-minute replay window ending three minutes after the signal.
The reported duration spans validation through report replay. SQLite report
persistence and HTTP serialization occur afterward.

## Module responsibilities

After adaptive execution, [diagnosis](diagnosis.md) reads a terminal
checkpoint, verifies the assessment and builds an IncidentReport extension
from the same SQLite evidence. External reports require replay verification.

The [offline evaluator](evaluation.md) sits outside the application and
exercises this path in fresh temporary stores before loading the answer key.
For trust boundaries see [security and reliability](security-reliability.md).

| Module | Responsibility |
| --- | --- |
| `app/adapters` | Trusted source catalog, bounded local loaders, canonical rows and selectors. |
| `app/assessment` | Verify a collection snapshot, assess symptoms and return a typed decision. |
| `app/schemas` | Signal intake, enums, timestamp normalization, strict boundary models. |
| `app/evidence` | Immutable evidence and references, integrity hashes, retrieval-boundary ID minting. |
| `app/hypotheses` | Competing hypotheses, contrary evidence, ordinal confidence. |
| `app/timeline` | Evidence-backed time events and timestamp precision. |
| `app/dependencies` | Upstream-provider to downstream-dependent graph contracts. |
| `app/tools` | Registry, fixture readers, gateway, requests, results and audit contracts. |
| `app/workflow` | Budgeted shared state, diagnosis claims, and incident reports. |
| `app/providers` | Provider-neutral protocol, deterministic fake, and bounded OpenAI-compatible transport. |
| `app/config` | Pydantic Settings configuration. |
| `app/api` | Synchronous investigations and scoped report, evidence, timeline, trace and health views. |

## Investigation flow

```text
signal validation
  -> initial evidence collection
  -> incident detection
  -> competing hypotheses
  -> bounded investigation plan
  -> read-only tool gateway + redaction
  -> evidence/timeline/dependency updates
  -> hypothesis evaluation
  -> causal verification + confidence assessment
  -> report or explicit inconclusive termination
```

Every future node must validate its input/output state, respect
`InvestigationBudget`, and stop rather than infer missing evidence.

## Security boundaries

The runtime has no generic shell, Python, filesystem, database-write, cloud-write,
repository-write, remediation, or unrestricted-network capability. A declared
tool must pass `ReadOnlyToolPolicy` before graph registration. Tool parameters,
errors, evidence content, and signal messages are sanitized before storage or
logging where the initial controls recognize a secret shape.

Initial regex redaction cannot detect every secret, PII value, encoding, or
contextual sensitivity. Future work needs field-level collection policies,
connector-specific allowlists, authorization, retention, and broader DLP.

## Local pipeline

Trusted startup code constructs Settings, SQLiteStore and a Registry.
register_fixture accepts logs, metrics or schema and maps exact resource aliases
to ordered Observation lists. Each observation needs a stable event UUID,
locator and content. Timestamp and JSON metadata are optional. Use opaque
non-sensitive aliases and versions. See app/demo.py for the composition.

Gateway snapshots the registry and binds one fresh state and resource set.
Only execute(ToolRequest) belongs on a future agent interface. It checks context,
operation, capability, both scopes and a strict limit (1–1000, default 100).
Only the alias and typed parameters reach the reader. Bytes above
MAX_RESPONSE_BYTES (default 262144) fail before JSON validation. The full
batch must validate. A prefix up to the lower of limit and MAX_RECORDS
(default 100) is retained. Use the INCIDENT_INTELLIGENCE_ settings prefix.
Empty complete batches succeed. Incomplete batches return partial and
carry a separate truncation flag. Oversized batches return failed with no facts.
Existing status wire values succeeded, rejected and timed_out correspond to
SUCCESS, DENIED and TIMEOUT. Invalid envelopes fail before gateway admission.

The gateway assigns source type, resource, version, retrieval time, call and
evidence IDs. It sanitizes before writing and publishes references only after
commit. Untrusted text remains inert data, including instructions. No prompt,
registration, settings or execution path consumes it as commands. Authorization
requires trusted Python adapters. Future connectors need scoped credentials,
service-side read restrictions, destination allowlists, bounded streaming and
native deadlines. Regexes can miss obfuscation and unusual PII and can mask
legitimate values. Never log requests, raw observations or exception bodies.

## Persistence and limits

SQLite user_version 4 adds one final report per investigation and retains investigations (i), calls (i,c), facts (i,e) and
occurrences (i,c,e). Each connection enables foreign keys. A single transaction
writes the audit, new facts and call links. Failure rolls back and attempts
one audit-only write. A total outage leaves only state and a safe log event.
Use get, count and list_evidence with investigation ID. Event ranges are UTC
[start,end), excluding unknown times. Unfiltered order puts unknown times last
and breaks ties by UUID. history lists calls in insertion order, optionally
filtered by evidence_id for provenance. Both lists default to 100, maximum
1000, with offset. Treat the database and repository as trusted internal
components. No encryption or tenant authentication is provided.

The [Task 05 planner](investigation-planning.md) revalidates the assessment
and uses the gateway's scoped options without invoking readers. SQLite adds
plans (i,p) and plan_facts (i,p,e) with composite foreign keys. Startup checks
the exact v1 schema before upgrading transactionally. Plan reads validate
scope, links and facts. The [controller](adaptive-investigation.md) stores
checkpoints keyed by investigation and sequence, linked to the active plan.
It claims one read before dispatch. Only the gateway writes calls and facts.
Plan updates and iteration outcomes commit together after each read.

A lock reserves one attempt before dispatch. Failure, saturation and timeout
consume it. Denials and exhausted requests cost zero. No automatic tool retries.
Settings cap state limits. The monotonic clock starts at gateway creation.
The smaller of per-reader and remaining time bounds waiting. Late results are
discarded. Running threads can continue and occupy the shared eight workers.
Admission caps outstanding reads at eight across all local investigations.
Saturation returns reader_capacity without queuing. Repeated request IDs
correlate distinct attempts. Only facts deduplicate across calls.
Validation and database writes may finish after a deadline. Duration ends
before persistence. A duplicate investigation ID cannot start a new budget.
Local restart requires the durable checkpoint and matching trusted context.
Distributed scheduling, ingress limits and provider enforcement remain future work.

Any Level 2 design must keep remediation separate and require human approval.
The investigator has no remediation operation.

## Block A reasoning boundary

The controller selects one strategy per investigation: offline deterministic,
simulated AI, or configured provider-backed AI. The provider boundary accepts
only a typed reasoning contract and returns proposals plus ranked IDs from a
validated context. `apply_reasoning` validates all claims/references against
the assessment and current scope, then stores only provisional hypotheses.
The controller persists a model-pending checkpoint before provider dispatch,
and checkpoints plan transitions with sequence-linked reasoning and read
records. On restart, an uncertain model call is not replayed. Provider output
cannot invoke the Gateway; the controller still executes only an action from
the persisted authorized plan. See [runtime AI](runtime-ai.md).

## Restoration and validation

SQLite initialization accepts the exact application v1 through v4 schema or an empty
unversioned database. Reads and duplicate reuse compare indexed identity,
origin and content against the fact payload. History checks returned audit
identities and occurrence links. There is no full database scrub on startup.
Offset pagination assumes a stable dataset between page reads.

State and report validation checks local links. A caller must resolve IDs
against the investigation store before relying on them. Revalidate serialized
state at boundaries because in-place list changes bypass model validation.
The test-only LangGraph probe explicitly carries lists forward on updates.
Concurrent graph merges remain outside this release.

## Offline sources

Trusted startup loads a [catalog](data-source-adapters.md) and registers one
read operation per source. A scoped reader receives an authorized alias,
validated page parameters and a gateway-owned scope, deadline predicate and
byte limit. It returns the existing Batch wire format. Only the gateway
creates evidence, records calls and publishes committed references. Local
readers have no database handle, model access or independent worker pool.
The same gateway continues to support two-argument in-memory fixture readers.

## Detection boundary

After collection stops, pass the trusted state, repository and application
policy to [assess](../app/assessment/engine.py). It checks persisted calls
and origins, reads digest-checked normalized content and returns an Assessment
without changing state, reservations or storage. Future nodes can merge the
status and severity update into revalidated state and retain the full result.

The update also includes distinct preliminary FailureDomain values. Keep
Assessment.domains with its episode-level support, counterevidence and
uncertainty for planning. Recheck ownership on restoration. Only Gateway
may retrieve source data. Assessment reads committed facts after collection.
