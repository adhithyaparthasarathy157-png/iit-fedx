# NEXUS presentation source

Editable 12-slide source for PowerPoint or Google Slides. Use a 16:9 canvas,
Inter, dark charcoal background, off-white body text, and restrained teal and
amber accents. Use flat layouts, readable evidence tables, and simple diagrams.
Do not use fabricated product screenshots or decorative metrics. Put each
speaker note in the presenter notes for its slide.

## Slide 1 — NEXUS

**On slide**

NEXUS
Incident intelligence for evidence-backed diagnosis
IITM FedEx SMART Center Hackathon 2026

**Visual**

Dark console canvas with a simple editable evidence-to-diagnosis line diagram.
Use three labeled evidence references flowing into one diagnosis panel. Mark it
as a product diagram, not a captured investigation.

**Speaker notes**

NEXUS helps an engineer move from an abnormal signal to a diagnosis supported
by retrieved evidence. Its investigation tools are read-only. Any proposed
correction ends at human review.

## Slide 2 — An alert identifies a symptom

**On slide**

An alert identifies a symptom. Engineers still need to establish what failed,
where it failed, and whether the evidence identifies its cause.

**Visual**

Three source rows labelled logs, schemas, and pipeline history. Connect them to
an incident timeline. Do not show production data or imply a live integration.

**Speaker notes**

The same user-visible failure can come from a schema change, an upstream task,
a permission change, or incomplete telemetry. A plausible explanation alone
does not establish an originating cause.

## Slide 3 — NEXUS keeps the evidence boundary visible

**On slide**

Observe the signal
Read scoped sources
Correlate observations
Report supported claims
Stop for human review

**Visual**

One horizontal workflow with the read-only gateway boundary called out between
NEXUS and source systems. Place human review as the terminal step.

**Speaker notes**

The controller has bounded investigation budgets. Source reads pass through an
authorized gateway. Remediation and approval records do not execute
operational changes. Retrieved text remains untrusted evidence.

## Slide 4 — Architecture

**On slide**

React and TypeScript console
FastAPI contracts and workflow controller
Scoped read-only gateway and adapters
SQLite evidence, decisions, and replay history

**Visual**

Editable component diagram. Show operational source data separate from the
NEXUS investigation database. Do not draw a write arrow from NEXUS to an
operational system.

**Speaker notes**

The repository contains offline adapters and a controlled local workload. The
controlled demonstration uses a separate operational SQLite database and a
separate NEXUS database. It is not a production connector deployment.

## Slide 5 — Investigation follows evidence

**On slide**

Signal → initial observation → eligible read → evidence update → hypothesis
review → diagnosis or abstention

**Visual**

Compact sequence with stop points for false alarm, missing evidence, exhausted
budgets, and unresolved cause. Use labels rather than animated activity.

**Speaker notes**

The persisted workflow records calls, evidence references, hypothesis events,
reasoning events, and stop reasons. A completed execution can still have an
inconclusive incident classification.

## Slide 6 — Resource identity guards causal claims

**On slide**

`landing.shipments` lost `zone`
The consumer error names `archive.shipments`
NEXUS does not attribute the failure to the landing schema

**Visual**

Show two separate dataset rows with the same table name. Put the removed field
only under `landing.shipments`; connect the error to `archive.shipments` and
mark the causal claim as unresolved.

**Speaker notes**

The regression test exercises this cross-dataset mismatch. Qualified identity
must match. An unqualified reference may resolve only when the retrieved
candidate is unique. Ambiguous identity keeps the originating cause
unverified. See `tests/test_diagnosis.py`.

## Slide 7 — Diagnosis shows support and uncertainty

**On slide**

Verified cause: supported by cited observations
Immediate failure: the observed operation that failed
Potential impact: downstream exposure not yet confirmed
Missing evidence: questions the investigation could not answer

**Visual**

Use a compact evidence table: citation, event time, source, observation, and
claim role. Distinguish event time from retrieval time.

**Speaker notes**

Confidence is ordinal and includes a rationale. It is not a calibrated
probability. Duplicate observations and repeated calls do not count as
independent evidence sources.

## Slide 8 — Level 2 prepares a human review package

**On slide**

Recommendation and target
Current and proposed state
Evidence and prerequisites
Risk and impact
Validation and rollback considerations

**Visual**

Show one readable approval-document page with a short summary and labeled
sections. Avoid a grid of nested cards.

**Speaker notes**

The reviewer can inspect the persisted plan and supporting evidence. Package
generation is explicit. Readiness is computed by the backend. The recommendation
is advisory.

## Slide 9 — Approval records a decision only

**On slide**

Draft → eligible for review → pending review → approved, rejected, or revision
requested

Recommendation approved. No operational changes have been applied.

**Visual**

Simple version lineage with a human decision marker. Add a stop symbol after
the review record and no outgoing operational action.

**Speaker notes**

Opening a workspace does not create a package or decision. Review decisions
carry package version checks and revision history. The application does not
claim authenticated reviewer identity unless authentication exists.

## Slide 10 — Evaluation is synthetic and bounded

**On slide**

Independent unfamiliar-resource set, 25 cases: detection 25/25, exact domain
25/25, severity 25/25, top hypothesis 22/22, root cause 4/4, causal links 5/5,
unsupported roots 0, citations 61/61

Prior Phase 4 set, 17 cases: detection 16/17, exact domain 17/17, verified
roots 2/2, unsupported roots 0, citations 37/37

**Visual**

Two compact tables with denominator shown for every score. Use no percentages
without the numerator and denominator.

**Speaker notes**

These are local synthetic suites, not organizer-held or production incidents.
The 25-case set is visible, not blind. Its expected labels were authored from
the observations before scoring; the runner executes cases before reading its
answer file. All runs used deterministic reasoning and zero model calls.

## Slide 11 — Controlled local demonstration

**On slide**

Independent shipment workload
Observed healthy processing
Isolated controlled failure
Read-only evidence collection
Human review is the final step

**Visual**

Use a verified screenshot from the completed launcher run. Label the data
controlled local telemetry. Do not show a mock screenshot as a live result.

**Speaker notes**

The operational processor owns its disposable test conditions. NEXUS must not
introduce the failure or change the operational database. The verified Python
launcher preserved the operational database hash, generated a pending package,
and recorded no human decision. The scenario uses synthetic local telemetry.

## Slide 12 — NEXUS supports an engineer’s decision

**On slide**

Read-only investigation
Evidence-linked reasoning
Bounded execution
Explicit uncertainty
Human decision boundary

**Visual**

Return to the evidence-to-diagnosis diagram from the cover. End at the human
review boundary.

**Speaker notes**

The controlled run used deterministic reasoning and zero model calls. Genuine
external AI participation, production integrations and organizer scoring
remain unverified.
