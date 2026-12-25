# Phase 1B diagnostic repair and Level 2 foundation

**Date:** 25 December 2026  
**Starting checkpoint:** `734d5b5`: Repair Level 1 investigation reliability

## Result

The requested focused repairs are complete. The original mismatches were
reviewed case by case and the two existing answer files remain unchanged. A new
independent 10-case synthetic regression set uses unfamiliar identifiers and
includes causal counterexamples. The report contract now exposes severity
rationale, completion status, and separate root-cause confidence while keeping
older serialized reports readable.

**Conclusion: LEVEL 2 IMPLEMENTATION READY WITH EXPLICIT LIMITATIONS.** The
structured diagnosis can be consumed by a future read-only Level 2 component.
No remediation recommendation, approval endpoint, or operational write
capability was added. External AI participation and production platform
integration remain unverified.

## Mismatch disposition

| Dataset / case | Baseline mismatch and retrieved evidence | Cause and disposition |
| --- | --- | --- |
| Phase 4 `fresh_schema_and_sql` | Expected confirmed SQL transformation, actual inconclusive. Controller retrieved `SQL parser rejected unexpected token near JOIN` and an unrelated schema snapshot. | **Normalization defect repaired.** The generic SQL parser pattern now recognizes parser rejection wording. It reports a proximate SQL failure and does not claim the unrelated schema as root cause. |
| Phase 4 `fresh_unknown_failure` | Expected confirmed / low with one `Checksum mismatch ... worker halted` error log; actual inconclusive. | **Operational impact defect repaired.** A generic, explicit terminal execution effect supports a low severity incident while leaving the failure domain and cause unclassified. |
| Phase 4 `fresh_pipeline_recovered` | Expected false alarm from one successful run that ended before the alert time; actual inconclusive. | **Evidence limitation retained.** No post-alert recovery or relevant health observation is present. A prior success cannot establish false alarm or recovery. |
| Level 1 `dependency_outage` | Expected cloud service, actual API dependency. Retrieved upstream edge, authoritative unavailable health, and a matching downstream log. Repeated edge retrievals were present under both endpoint resource scopes. | **Evidence normalization defect repaired.** Identical copies of one evidence event are now deduplicated; genuinely different versions remain a conflict. Verified upstream health becomes the primary domain and the same log is not double-counted as a second API failure. |
| Phase 4 `fresh_upstream_health` | Same domain mismatch, with warehouse-to-reader edge, unavailable warehouse health and a log naming the warehouse. | **Same normalization defect repaired.** Linked authorized health is retained through direct dependency evidence; the unique upstream cause is verified. |
| Level 1 `unfamiliar_signal` | Expected unknown, actual infrastructure, from `worker terminated by SIGKILL after node eviction`. | **Ambiguous expected outcome.** Explicit node eviction supports infrastructure. The result remains classified rather than being weakened to match the unknown label. |
| Level 1 `quality_failure` | Expected medium, actual low from one failed freshness check with no stated unit, duration, downstream impact or execution scope. | **Insufficient evidence / ambiguous label.** The observed check failure supports a low impact. No severity escalation is justified by the available row. |
| Level 1 and Phase 4 false alarms | Expected low, baseline unknown. Both have authoritative healthy service observations. | **Severity policy repaired.** Direct authoritative healthy service counterevidence maps a false alarm to low severity. Indirect counterevidence alone keeps severity unknown. |
| Phase 4 `fresh_possible_service_outage` | Expected medium, baseline high. One short-window unavailable health row and a later exact-service read-no-response log; no breadth, criticality, or sustained-duration evidence. | **Severity policy repaired.** An isolated outage is medium; high and critical require broader or sustained observed impact. The causal claim cites the matching health and log records. |
| Level 1 `config_mismatch` | Expected originating configuration cause, but the configuration and error lack matching environment/version identity in the error payload. | **Conservative abstention retained.** The log supports a proximate configuration failure. Without active version and environment correlation, root cause remains unverified. |
| Phase 4 `fresh_schema_type_change` | Expected root with an exact `tracking_code` STRING-to-INTEGER transition and matching consumer type error, but no table in the error. | **Reusable causal repair.** A tableless error can join to exactly one retrieved same-resource schema transition only when column and old/new types match. A second matching table is a counterexample and withholds root verification. The claim records the missing table identity and retrieved-set scope as uncertainty. |
| Other expected proximate claims | Direct log or operational findings identify a proximate failure; root cause is absent. | The report retains proximate claims and unresolved cause separately. Additional originating causes were not invented to improve labels. |

Across the Level 1 and Phase 4 answer sets, the only remaining status/domain/
severity/primary/root mismatches are `fresh_pipeline_recovered`,
`quality_failure`, and `unfamiliar_signal`, plus the conservative
`config_mismatch` root abstention. These outcomes follow the evidence
limitations above. The independent Phase 1B labels are separate and do not
replace either existing answer set.

## Changes

- Candidate decision signatures now include verified support, contradiction,
  context, ordering, status and evidence content. Step traces separately record
  whether the controller's next action policy changed and whether the evidence
  decision changed. Empty, duplicated or merely repeated resource observations
  do not count as changed decisions.
- Offline timeout handling can replan to an eligible alternative under the
  existing call and time budgets.
- Assessment deduplicates byte-identical retrieved events, preserves real
  event conflicts, follows only directly evidenced dependency edges, and
  distinguishes broad/sustained outage severity from an isolated outage.
- Error normalization recognizes SQL parser rejection. Explicit worker/task/job
  termination supports an observed low-severity impact without assigning a
  mechanism or failure domain from the alert wording alone.
- Root correlation uses the latest applicable health state. A prior healthy
  sample does not contradict a later outage. Matching service no-response logs
  are included in the cited proximate cloud claim.
- Reports include `assessment.severity_rationale`, `completion_status`, and
  `diagnosis.root_cause_confidence`. Existing severity, incident confidence,
  immediate cause, contributors, origin, affected and potential impact,
  timeline, dependencies, causal references, alternatives, gaps and limitations
  remain in the existing report. New fields have backward-compatible defaults.
- The frontend surfaces severity basis and completion status, and exports them
  with the report. Root-cause confidence is distinct from overall incident
  confidence.
- `examples/controlled_ops_demo.py` is an independent shipment processor using
  its own disposable SQLite database. It produces successful, failed and
  recovered execution events. NEXUS reads only its JSONL telemetry through the
  configured local live connector.

## Before and after

The baseline values are the previous Phase 1B starting report. Each benchmark
uses the same unchanged observations and answer keys, and runtime loads labels
after execution.

| Measure | Level 1 baseline: current (18 cases) | Phase 4 baseline: current (17 cases) |
| --- | ---: | ---: |
| Detection | 18/18: 18/18 | 14/17: 16/17 |
| Exact domains | 16/18: 17/18 | 15/17: 17/17 |
| Severity | 16/18: 17/18 | 12/17: 16/17 |
| Primary hypothesis | 12/14: 13/14 | 11/13: 13/13 |
| Supported root cause | 3/4: 3/4 | 1/2: 2/2 |
| Verified causal links | 11/12: 11/12 | 9/12: 12/12 |
| Unsupported root diagnoses | 0: 0 | 0: 0 |
| Citation resolution | 47/47: 46/46 | 31/31: 36/36 |
| Bounded investigations | 18/18: 18/18 | 17/17: 17/17 |
| Eligible action options / executed | not recorded: 10/4 | not recorded: 10/4 |
| Decisions changed by new evidence | 2 changed steps: 4 | 2 changed steps: 4 |

The changed-step counter now reflects a changed candidate/evidence decision,
not merely a changed stop label. Eligible actions remain infrequent because
most benchmark cases are explicit at initial read or lack a safe useful next
source. No calls are forced to increase activity counts.

The new independent set scores **10/10** detection, domains, severity, and
verified relationship tuples; **9/9** primary hypotheses; **3/3** labeled root
causes; **0** unsupported roots; **28/28** evidence references; and **10/10**
bounded cases. It exercised 19 eligible action options, executed 6 actions,
and recorded 6 decision changes. Two matching provider cases differ only in
health evidence and reach different root conclusions. A unique tableless type
transition verifies; two matching transitions abstain. This is focused visible
synthetic regression coverage, not a blind evaluation.

## Controlled local operational demonstration

A separate processor wrote a disposable SQLite database and executed a
successful shipment query. It then renamed a column in its own database,
observed the resulting SQLite query failure, repaired the column, and executed
a later successful query. It wrote all three actual execution events to a
local JSONL log. One abnormal signal at the failure timestamp entered NEXUS
through `/live/investigations`.

NEXUS retrieved three log records and reported a confirmed medium
`schema_contract` incident, one failure finding, one recovery
counterobservation, complete investigation status, and three referenced
records. Root cause remained unresolved because the authorized live connector
exposes logs only and no schema history. The processor and NEXUS used separate
databases; NEXUS performed reads only. This was a controlled local run, not a
production integration.

## Execution reliability and contracts

The existing application-level failure paths remain separated: provider
unavailability, malformed/rejected structured response, evidence-reference
validation, budget exhaustion, deadline, timeout, source failure, no eligible
action, deterministic fallback and completed observation are distinct in the
checkpoint/report. Focused tests cover offline source-timeout replanning,
provider error classes, response validation/accounting, replay, and backward
report serialization. The original historical first-attempt failure was not
reconstructed from historical evidence and remains unresolved.

The typed Level 2 input is the existing `Report` plus its nested `Diagnosis`,
`Assessment`, `CausalClaim`, `Impact`, timeline, dependencies and evidence
references. New explicit root confidence and completion fields close the
identified ambiguity without introducing a duplicate contract. No repair or
write action exists in this change.

## Acceptance criteria

| Criterion | Status | Evidence |
| --- | --- | --- |
| B01 | PASS | Every mismatch in both unchanged visible answer sets was reviewed in the mismatch disposition above. |
| B02 | PASS | SQL parser rejection, terminal execution effect, duplicate-event normalization and direct upstream health correlation are covered by regression cases. |
| B03 | PASS | One severity policy emits evidence-backed rationale, and report/export surfaces it. |
| B04 | PASS | Domains cite retrieved findings; exact domain agreement is 17/18 and 17/17. |
| B05 | PASS | Root verification improved from 1/2 to 2/2 in Phase 4 with zero unsupported roots. |
| B06 | PASS | Zero unsupported roots in both existing benchmarks and the independent set. |
| B07 | PASS | Decision signatures observe support, contradiction, context, evidence content, candidates and stop/action selection. |
| B08 | PASS | Paired provider health cases change the root conclusion; 19 opportunities, 6 executed actions, 6 meaningful changes in the focused set. |
| B09 | PARTIAL | Failure classes remain distinct and timeout fallback is tested. The original first-attempt incident has no sanitized historic trace and remains unresolved. |
| B10 | PASS | Runtime is offline deterministic with provider `mock`; simulated tests are identified and no external call was made. |
| B11 | PASS | Independent processor produced three actual events; NEXUS read all three, verified incident/recovery, and retained root uncertainty. |
| B12 | PASS | NEXUS connected only to the read-only live-log route; the separate demo alone changed its disposable database. |
| B13 | PASS | Legacy JSON without new report/assessment fields validates with safe defaults; no private history was opened or changed. |
| B14 | PASS | Existing typed report contains requested diagnosis, impact, causal, evidence, timeline, dependencies, alternatives and gaps, with explicit completion/root confidence. |
| B15 | PASS | All existing Playwright journeys passed with report summary/export changes. |
| B16 | PASS | No genuine external AI was called. Runtime reports model unavailable, zero calls; genuine participation remains unverified. |

## Verification

- `.venv\Scripts\pytest.exe -q`: **305 passed**.
- Ruff checks: **passed**; 101 Python files are formatted.
- `evaluation.level1_benchmark.run`: both original datasets rerun with labels untouched.
- `evaluation.phase1b_benchmark.run`: independent 10-case regression set passed.
- Frontend typecheck: **passed**.
- Frontend production build: **passed**, with the existing nonfatal dependency `use client` notices.
- `npm test`: **all browser journeys passed**; simulated model requests remained clearly identified.
- Controlled processor/live investigation: **passed**, one signal, three retrieved events, failure and recovery evidence, unresolved root.
- `GET /health`: **ok**.
- `GET /runtime`: `offline_deterministic`, provider `mock`, AI unavailable, zero model calls in the final isolated database.
- Biome lint remains blocked by Windows Application Control, as documented in Phase 1.
- No external model request, deployment, push or merge was performed.

Start the controlled processor with a new empty temporary directory using the
instructions in [controlled local demo](../examples/controlled-ops-demo.md).
The NEXUS app is running at <http://127.0.0.1:8019/> with a disposable local
database and the demo log connector configured.
