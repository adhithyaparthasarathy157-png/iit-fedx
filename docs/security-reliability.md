# Task 08 · Security and reliability engineering checks

These are offline regression checks, separate from independent Audit 03.
No live cloud endpoint, model, real credentials or external telemetry is used.
Threats include hostile text, invalid proposals, unsupported claims, damaged
storage and interruption between reads. Trusted components are application
code, approved reader registrations, the local filesystem and caller identity.
UUID scoping does not authenticate tenants.

## Findings and controls

* Eight initial privacy tests failed. Synthetic pwd, mobile, dsn and customer
  identifier fields escaped masking. The redactor now recognizes these keys
  and an additional spaced international phone format. The regression checks
  inspect serialized evidence and local SQLite data, not only console output.
* Two distinct run names masked to the same placeholder could establish a
  false prerequisite link. Same-execution comparisons now reject masked
  identifiers. Task and resource relations must come from normalized fields.
* The diagnosis report minimizes intake content and uses controlled summaries.
  Logs, ticket history and free text cannot select actions. Advisory review
  receives IDs and domains only. Extra commands and budget overrides fail
  structured validation. Live-model behavior remains untested.
* Controller checkpoints retain plan, call and evidence identifiers, budget
  consumption, outcomes and stop reasons. Recovery emits a structured local
  event with counts, sequence and pending status. Benchmark JSON records
  normalized case outcomes and timing without retrieved narratives.
* A reservation lacking a confirmed call remains interrupted. Durable calls
  survive rollback of the subsequent plan. Independent connections exercise
  the bounded three-second SQLite writer wait. Recovery checks conflicting
  scope, malformed history, pending requests and concurrent ownership.

## Test map

| Category | Paths under tests |
| --- | --- |
| Functional diagnosis and impact | test_diagnosis.py |
| Security and privacy | test_privacy.py, unit/test_security.py, unit/test_provider.py, test_planning.py |
| Reliability and database faults | test_resilience.py, test_pipeline.py |
| Persistence, competing recovery and budgets | test_controller.py |
| Evaluation and resource measurements | test_benchmark.py, evaluation/benchmark.py in the project root |

## Remaining risks

| Risk | Severity | Ownership and response |
| --- | --- | --- |
| Unrecognized PII, opaque credentials, sensitive aliases and identifiers | High before real intake | Security owner before live integration. Restrict input fields and use reviewed DLP. |
| Local database writer or untrusted registration can subvert integrity | High outside trusted host | Platform owner before shared deployment. Enforce identity, access and immutable exports. |
| Cooperative timeout leaves a worker busy | Medium | Runtime owner. Existing eight-slot cap bounds outstanding reads. Require native cancellation for live connectors. |
| Validation or persistence exceeds a dispatch deadline | Medium | Runtime owner. Stop further dispatch and reconcile the journal. Instrument commit latency before setting an SLA. |
| UTC clock rollback across restart or changing export contents | Medium | Operations owner. Require synchronized clocks and stable input snapshots. |
| Distributed workers and tenant authentication | High before multi-user use | Deployment owner. Restrict to one trusted machine. No distributed guarantees. |
| Weak domain coverage, narrow causal rule and ordinal confidence | High for generalization | Diagnosis and evaluation owners. Review independently in Audit 03 and use fresh blind cases. |
| Prompt safety with an external provider | High before enabling | AI security owner. Keep live models disabled pending adversarial evaluation and provider-side limits. |

Digest comparisons detect accidental inconsistency. They do not authenticate
a malicious writer. Synthetic hostile fields and control failures establish
specific observed behavior, without proving exhaustive security.
