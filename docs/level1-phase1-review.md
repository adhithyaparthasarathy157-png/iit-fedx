# NEXUS Phase 1 Level 1 review

**Date:** 25 December 2026  
**Scope:** Local repository reliability, diagnosis, integration and verification.  
**Runtime checked:** `offline_deterministic`, provider `mock`, isolated disposable SQLite database.

## Executive result

The application starts and completes bounded, read-only investigations. The
schema flow previously missed its relevant schema source during initial
collection; it now retrieves that source and verifies the removed-column cause.
The backend suite and frontend journeys pass. Visible synthetic evaluations
still miss some labels, and no genuine external model or unfamiliar live
incident was independently verified. Level 2 should wait for those external
checks and further diagnosis evaluation.

**Conclusion: NOT READY ? SPECIFIC APPLICATION DEFECTS REMAIN.** Detection,
exact-domain, severity and root-cause agreement still miss visible expected
labels. External verification is also pending. This checkpoint is a repaired
local foundation, not evidence of hackathon-level field accuracy.

## Initial architecture findings

- The workflow is composed from a signal, authorized catalog, bounded Gateway,
  assessment, planner/controller, diagnosis, and replay verification.
- Initial discovery stopped following candidate-specific evidence priorities
  when the normal planner did not expose the preferred source as an action.
  In the schema demo, it read dependencies and repository data while omitting
  the schema snapshots needed to verify the root cause.
- Several diagnosis joins were too loose or too strict: configuration evidence
  did not require matching environment and version; health checks could ignore
  a later outage after recovery; missing event times could enter temporal
  comparisons; and schema changes needed exact table/type matching.
- A failed read could prematurely stop an offline investigation despite
  remaining useful actions. Returned provider responses rejected later by
  controller validation could also be missing from usage accounting.
- The live UI conflated source observation errors with investigation errors and
  suppressed retry of a failed event. Model Activity could describe a failed
  or uncertain no-model result as completed.

## Repairs and execution flow

Initial collection now evaluates the current assessment and candidates after
 each bounded read. It prioritizes authorized candidate test sources even when
the follow-up planner did not expose that source as an eligible action. It then
reassesses the evidence. Follow-up selection remains with the existing planner
and controller. Failed external reads can be followed by another useful read
in offline mode. Internal reader failures remain classified as failures.

Diagnosis now requires configuration environment/version agreement, uses the
latest relevant health state, skips temporal causal ordering when timestamps
are absent, and requires matching table and type evidence for schema-change
causal claims. Generic log patterns now recognize type mismatch and denial
language. Provider usage accounting retains returned attempts and usage when
later validation rejects a response. Frontend live retries preserve the event
until investigation succeeds, and activity labels reflect actual outcome.

Runtime flow: one signal enters an authorized read-only catalog; discovery
selects bounded reads; each successful read is persisted as evidence with
provenance and triggers assessment; the controller replans under limits; the
diagnoser emits cited findings, gaps and confidence; replay verification checks
the report against persisted evidence. No investigated-system write tool is
available in this Level 1 path.

No evaluation answer keys are injected into runtime. Scenario-specific
conclusions were not added. The `demo_level1` fixtures remain explicitly
synthetic. The application reports provider `mock`, model unavailable, and
zero model calls in the verified local run. No mock result is represented as a
real external investigation.

## Evaluation

Visible, separately authored synthetic datasets were rerun with labels loaded
after runtime execution:

| Measure | Phase 4 (17 cases) | Expanded Level 1 (18 cases) |
| --- | ---: | ---: |
| Detection agreement | 14/17 | 18/18 |
| Exact domain set | 15/17 | 16/18 |
| Severity agreement | 12/17 | 16/18 |
| Primary hypothesis | 11/13 | 12/14 |
| Supported root cause | 1/2 | 3/4 |
| Verified causal links | 9/12 | 11/12 |
| Unsupported root diagnoses | 0 | 0 |
| Citation references resolving | 31/31 | 47/47 |
| Bounded investigations | 17/17 | 18/18 |
| Adaptive steps / model calls | 2 / 0 | 2 / 0 |

These cases are visible and synthetic. They do not establish blind or real-world
generalization. The schema-type case lacks an error-side table name and remains
unverified rather than inferred from temporal proximity.

## Acceptance gates

| Gate | Status | Evidence or limitation |
| --- | --- | --- |
| A01 | PASS | `scripts/start.ps1 -Port 8019` started; `/health` returned `ok`. |
| A02 | UNVERIFIED | Final runtime uses a fresh disposable database; existing user history was not opened. |
| A03 | PASS | Application and demo end-to-end tests exercise one-signal investigation. |
| A04 | PASS | Gateway/catalog tests and local live-file journey use retrieved authorized records. |
| A05 | PASS | Controller and runtime reasoning tests verify reassessment after reads. |
| A06 | PASS | Matched evidence/controller tests and source-priority tests verify changed collection and decisions. |
| A07 | PASS | Benchmark runtime loads observations before answer labels; label separation is tested by the runner design. |
| A08 | PASS | Runtime reports `offline_deterministic`, `mock`, and zero model calls; live failures show errors and retry. |
| A09 | PASS | Generic evidence patterns and shared controller paths are used; no scenario conclusion branch was added. |
| A10 | PARTIAL | Synthetic incident scenarios pass, but no genuine operational platform incident was supplied. |
| A11 | PARTIAL | Synthetic false-alarm journey passes; no external incident stream was checked. |
| A12 | PASS | Insufficient-evidence scenario returns an undetermined cause and communicates gaps. |
| A13 | PARTIAL | Evidence-backed domain logic is tested; exact domain agreement is 15/17 and 16/18. |
| A14 | PARTIAL | Severity rationale is present; agreement is 12/17 and 16/18. |
| A15 | PASS | Contradiction-aware revision tests preserve supporting and opposing evidence. |
| A16 | PASS | Timestamp and causal-order tests cover missing and reordered timestamps. |
| A17 | PASS | Gateway scope and dependency traversal tests enforce authorized resources. |
| A18 | PASS | Causal links resolve to retrieved references (31/31 and 47/47); unsupported root count is zero. |
| A19 | PASS | Temporal-only evidence tests reject causal claims without an independently supported mechanism. |
| A20 | PARTIAL | Confidence is evidence-linked, but no calibration study establishes probability quality. |
| A21 | PASS | Reports include missing evidence, next checks and limitations where applicable. |
| A22 | PASS | Bounded benchmark cases pass 17/17 and 18/18; budgets are enforced in Gateway/controller tests. |
| A23 | PASS | Stop-reason tests distinguish unavailable sources, low value, budget and no candidate. |
| A24 | PASS | Provider attempt/usage accounting regression tests cover returned responses rejected later. |
| A25 | PASS | Reader/source errors and provider/controller errors have distinct statuses and retry behavior. |
| A26 | PASS | Provider-independent reasoning contract tests use isolated deterministic doubles. |
| A27 | PASS | Local runtime states AI is unavailable and model calls are zero; no genuine AI claim is shown. |
| A28 | PARTIAL | A local synthetic live-file journey uses actual retrieved file records; no live platform connector was configured. |
| A29 | PASS | Upload isolation and investigation scope tests cover separation of uploaded evidence. |
| A30 | PASS | Replay and persisted-event tests verify reconstruction from actual stored events. |
| A31 | PASS | Report serialization and replay verification tests compare reports to investigation state. |
| A32 | PASS | Human-readable report/export journeys preserve evidence references. |
| A33 | PASS | Level 1 path exposes read operations only; authorization and scope tests pass. |
| A34 | PASS | Redaction and untrusted-evidence tests cover secrets and instruction-like content. |
| A35 | PASS | Frontend browser journeys pass, including investigation, export, live failure and retry. |
| A36 | PASS | One-command startup script completed and left the local server running. |
| A37 | UNVERIFIED | No external provider was configured or called; genuine model participation is not established. |
| A38 | PARTIAL | Reports expose structured diagnosis, evidence, confidence, impact and gaps; Level 2 consumption is not yet implemented or verified. |

## Verification and blockers

- `.venv\Scripts\pytest.exe -q` ? **302 passed**.
- `.venv\Scripts\ruff.exe check app` ? **passed**.
- Frontend `npm run typecheck` ? **passed**.
- Frontend `npm run build` ? **passed** with nonfatal dependency `use client` notices.
- Frontend `npm test` ? **passed all journeys**, including live observation failure and retry.
- Local live-source browser journey against a temporary synthetic JSONL file ? **passed**, retrieved one evidence record.
- `/health` ? **`{"status":"ok","version":"0.1.0"}`**.
- `/runtime` ? **offline deterministic, provider mock, model unavailable, zero calls**.
- Frontend `npm run lint` ? **BLOCKED**: Windows Application Control blocked Biome's `biome.exe`. No policy workaround was attempted.
- External model verification ? **not performed**; no provider credentials or connection were configured.

The working app is at <http://127.0.0.1:8019/> and API docs at
<http://127.0.0.1:8019/docs>. It uses a disposable database and will not show
prior user investigations.

## Changes and checkpoint

Changed files:

- `app/assessment/log_failures.py`
- `app/demo_level1.py`
- `app/workflow/controller.py`
- `app/workflow/diagnose.py`
- `app/workflow/discovery.py`
- `docs/autonomous-investigation.md`
- `docs/causal-reasoning.md`
- `docs/decisions.md`
- `docs/evaluation.md`
- `docs/requirements-traceability.md`
- `frontend/src/pages.tsx`
- `frontend/src/workspace.tsx`
- `frontend/tests/examine.mjs`
- `frontend/tests/live-source.mjs`
- `tests/test_block_a1.py`
- `tests/test_diagnosis.py`
- `tests/test_runtime_reasoning.py`
- `docs/level1-phase1-review.md`

A local commit will be recorded after the final diff review. No push or merge is part of this phase.
