# Architecture decisions

## D1: Create a nested repository

The supplied workspace was empty and was not a Git repository. Task 01 lives in
the new `incident-intelligence` repository so the workspace can safely host
future hackathon material without conflating unrelated files.

## D2: Use CPython 3.11 for this foundation

The requested Python 3.12 was not installed. CPython 3.11.16 was available and
is supported by the selected FastAPI, Pydantic, LangGraph, NetworkX, Structlog,
Pytest, and Ruff ranges. `pyproject.toml` records `>=3.11,<3.13`; the lockfile
records the exact resolved set. Moving to 3.12 is a future environment upgrade,
not an application redesign.

## D3: Pydantic models as the shared workflow state

Pydantic gives strict validation and JSON serialization at boundaries. A future
LangGraph integration can pass `InvestigationState.to_graph_state()` between
nodes and revalidate on receipt. Only the deterministic compatibility test instantiates a graph.

## D4: Runtime tools are allowlist-only reads

The capability policy rejects writes, execution, and unrestricted network access
before a tool can be registered. This is stronger than relying on a prompt to
avoid remediation.

## D5: Keep the provider boundary isolated

The provider protocol and deterministic fake keep offline runs reproducible.
An OpenAI-compatible structured-output transport is connected to the
investigation loop behind explicit configuration. Controller and transport
checks use isolated test doubles. Genuine external provider execution and
provider-specific schema support remain unverified.

## D6: Initial secret redaction is defense in depth

Common credential patterns and sensitive keys are masked before logging or
application storage. This does not establish complete secret or PII protection;
the system records that limitation rather than claiming comprehensive coverage.

## D7 — Preserve observation identity

SHA-256 covers only the trimmed, sanitized UTF-8 content. The deduplication
key prefixes the investigation UUID to a hash of a fixed JSON array of source
type, sanitized locator, resource alias, stable event UUID, UTC event time
and content digest. Distinct event UUIDs survive identical masked text.
Readers must provide unique, stable IDs across their source namespace.
Reused IDs and indistinguishable sanitized fields can merge. A changed
digest creates a new fact. The first metadata snapshot is retained and
each subsequent call links to it once. Hashes detect content changes and
provide no source authentication. Metadata uses immutable mappings and tuples.

## D8 — Single owner and internal SQLite

One live gateway per fresh investigation keeps monotonic timing local.
SQLite uniqueness blocks restarts with reset limits. This trades resumability
for simpler accounting. Only trusted gateway code receives the internal writer.
The state holds references and audits. Providers have no storage dependency.

## D9 — Reject ambiguous restored data

Reject unexpected schema definitions without automatic migration. Revalidate
facts on reuse and check audit links on retrieval. Verified diagnoses require
verified claims with support. These checks establish internal consistency.
Source authenticity and causal truth require independent evidence review.

## D10 — Bound fixture dispatch

A process-wide slot follows each submitted reader until completion. This
bounds outstanding work during repeated timeouts. A saturated attempt is
charged and audited so callers cannot silently retry without a budget cost.
Request IDs are correlation fields. Each invocation has its own call ID.

## D11 — One retrieval boundary

Use a typed row and query per category with shared parsing, authorization
and normalization. The existing registry binds operation to capability and
evidence type. Extend its readers with cooperative deadlines. Keep parser
diagnostics numeric so malformed data cannot enter audit messages.

## D12 — Small immutable exports

Rescan one bounded export per request. Sort by UTC event time and source
position before slicing. Offset pages require unchanged exports and filters.
Native IDs survive reordering. Absent a native key, a file digest and ordinal
preserve repeated occurrences within one version. Changes to the export can
therefore produce new facts. No cache or schema migration is required.

## D13 — Explicit detection policy

An application-supplied cutoff makes offline replays reproducible. Explicit
upper bounds and source allowlists avoid learning thresholds from demo cases.
Separate observed disruption, potential exposure and ordinal confidence.
Keep the provider interface available for future reasoning only.

## D14 — Verify content before interpreting it

The existing digest covers sanitized content. Parse that representation
and compare resource, time, tool and ownership with the audit. Ignore
unchecked metadata copies. Preserve JSON delimiters on repeated redaction
of masked assignments. Unsupported normalized content adds a coverage gap.
A mismatched audit or digest fails closed.

## D15 — Preliminary operational domains

Audit 02 reuses FailureDomain for observed disruption. Keep alternatives
and counterevidence per episode. A dispute removes that group's impact
from severity scoring while independent failures remain eligible. The
organizer rubric is unavailable. Thresholds and metric mappings stay in
trusted application policy. Diagnosis and planning remain later work.

## D16 — Evidence-linked offline planning

Task 05 now evaluates a bounded set of possible mechanisms per assessment.
Keep health authority and freshness in Task 04. Preserve contrary observations
even after recovery. Rank selective checks first and leave execution to Task 06.
An optional structured review can only point to a saved candidate with exact
citations. It has no authority to generate tool inputs or change rankings.

## D17 — Append-only plan snapshots

Store each plan with its assessment and policy in the existing evidence database.
One composite link table enforces investigation ownership for all cited facts.
This requires a verified v1 to v2 upgrade and avoids a parallel database or
mutable copies of assessment history. Stable candidate IDs enable comparison
between snapshots. Runtime scheduling and model accounting remain separate.

## D18 — Deterministic adaptive reads

Task 06 takes one action from the verified Task 05 plan, then recomputes
assessment and planning from the gateway audit. Sequential control keeps
budget decisions and stop reasons explicit. No graph or provider is necessary.
Only false-alarm triage can finish conclusively. Diagnosis remains Task 07.

## D19 — Recover by reconciling the gateway audit

Extend D8 with a controlled restart path. Claim an action in SQLite before
dispatch and compare the previous checkpoint inside each write transaction.
Persist the new plan and step together. Reconcile a committed gateway call by
request identity after interruption. If the outcome is unknown, stop safely.
This trades automatic retry for protection against duplicate reads.

## D20 — Verify a mechanism within an explicit scope

Report an immediate scheduler blockage only when a unique structured
prerequisite relation explains the observed episode. Keep the initiating
defect unknown. Render alternatives and opposing observations without
promoting a ranked hypothesis, a change or an edge into a cause.

## D21 — Separate evaluation data and safe identifiers

Execute observations twice before loading labels. Compare normalized native
references, abstention and evidence gaps as well as incident status.
Redaction placeholders cannot establish shared execution identity.
Keep telemetry local and avoid raw provider or incident narratives.

## D22 — Connect model reasoning through the existing controller

Block A routes structured model proposals and action rankings through the
existing investigation controller. Keep deterministic planning as the
baseline, persist model-call outcomes before/after provider dispatch, and let
the Gateway remain the only read authority. Expose timeline/dependency
references as contextual evidence, not causation. Do not persist prompts or
chain-of-thought. Simulated policy runs are labelled as simulated. See
[runtime AI](runtime-ai.md) for mode and accounting behavior.

## D23 - Replan on useful alternatives and verify causal links

An offline investigation continues after a failed read when a distinct,
authorized action remains. The plan's lack of a currently supported hypothesis
does not override an available test. Preserve the failed call in the audit and
stop uncertainly when the remaining plan has no useful action. Count provider
attempts and reported usage even when a returned response fails controller
validation. For configuration causes, require the event to identify the exact
configuration version and environment. For dependency outages, use the latest
matching health state before the dependent failure. Missing event timestamps
cannot establish causal order. These checks preserve uncertainty where the
evidence does not join the observations. See [causal reasoning](causal-reasoning.md).
