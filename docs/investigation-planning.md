# Task 05 · Offline investigation planning

Run `python -m app.demo_planning` in the project environment. The sorter
example compares a failed quality check with a failed run followed by success.
It proposes reading the effective configuration to check the disputed run,
then the column contract for the quality alternative. Shared logs rank last.
No proposed action runs. After any read, reassess before using another action.

## Calling the planner

Pass the same trusted state, SQLiteStore, Gateway and Policy used to create the
Assessment to `app.hypotheses.planner.plan(state, store, gateway, policy, assessment)`.
Call only after collection is quiescent. The planner recomputes the assessment
from persisted calls and facts and requires equality. It obtains the exact
validated observations from that pass. The gateway checks context identity,
resource scope and input schemas. Only Gateway.execute can dispatch a read.
A proposal neither reserves a call nor grants access.

## Findings and alternatives

InvestigationPlan records the original assessment and policy, target, creation
time, candidates, context IDs, unavailable tools, actions, capacity and stops.
Candidate extends Hypothesis. Its stable ID uses investigation, signal and
domain. Each new snapshot reevaluates status and links alternatives by ID.
The assessment retains individual observations and their roles. A candidate
contains an inferred mechanism, assumptions, uncertainties, source aliases,
support, opposing references and evidence to seek. It never certifies a cause.

One candidate per observed provisional domain merges groups conservatively.
For example, a failed job can suggest interrupted execution. A change in
columns of the same dataset and table strictly before a pipeline or quality
symptom can additionally suggest a consumer mismatch. This is indirect.
The schema IDs are context and the affected consumer is an assumption.
A changed schema alone cannot trigger that candidate. Other mapped metric
domains use a generic degradation hypothesis. Without a defensible domain
the planner abstains, even if a symptom warrants attention.

Task 04 governs resource and correlation checks, authoritative health sources,
event windows, duplicates and revisions. Repeated retrieval of one fact adds
no support. Multiple versions in the validated window are excluded. A duplicate
native ID within an export leaves one observation and partial coverage.
Recent historical incidents and scoped dependency edges remain context.
Edges prompt a check for actual use. No downstream impact is inferred.
There is no independent-source guarantee. Correlated observations, multiple
feeds and repeated samples earn no count bonus.

## Ordering and stops

* First priority means supported at medium ordinal confidence. Direct domain
  evidence has adequate coverage and no reported counterexample.
* Secondary means inconclusive at low confidence. Coverage is incomplete,
  evidence indirect or a success challenges persistence. A later recovery
  does not disprove a prior outage. Ties sort by domain. Severity is separate.
  Neither tier estimates probability. There is no high-confidence cause tier.
* Actions use untried scoped adapters for the affected resource within the
  assessment window, including the cutoff. Failed or partial reads are flagged
  and never automatically retried. An untried source may still be offline.
  One proposal per category, choosing the first eligible alias lexically.
  Selective checks come before shared checks, then checks addressing contrary
  evidence, then broader coverage, then lexical operation. Each costs one
  attempt. This ranking is qualitative and cannot guarantee discrimination.
* The cap is the smaller of gateway capacity and the requested limit
  (default five, maximum ten). Exhausted time, iterations, calls or a closed
  investigation prevent further proposals. A false alarm stops immediately.
  Insufficient evidence or no supported candidate prevents a conclusion.
  Indistinguishable means no selected read tests a subset. Corroborating reads
  may still help. Unavailable sources or low remaining value can require human
  input. With actions, stop after a read and refresh the assessment.

## Persistence, model boundary and tests

SQLite v2 introduced snapshots and investigation-scoped fact links in one
transaction. Use store.get_plan(investigation_id, plan_id) to reload. Historical
snapshots retain earlier statuses. Trusted local access is required. Rollback
of the application to an earlier schema requires a pre-upgrade backup.
Task 06 adds [v3 checkpoints](adaptive-investigation.md) for controlled execution.

Generation and ranking are deterministic apart from timestamps and request
and plan IDs. Optional review.review accepts a saved plan ID, store, state and
injected provider. It sends only domain labels and IDs. A response can select
one existing candidate with its exact citations and a constrained review focus.
It cannot edit the plan. No model contributes to persisted reasoning. Review
is transient, uses seed zero and a cooperative one-second timeout. Missing
providers, invalid output and errors leave the offline plan intact. Unknown
usage exhausts the remaining token allowance conservatively. The interface
cannot enforce a provider-side token ceiling or interrupt blocking Python.
Only fake providers have been tested. Keep live integrations disabled.

Run `pytest tests/test_planning.py` for independent synthetic exports, hostile
text, conflicting evidence, authorization, eligibility, budgets, model failures,
migration, rollback, restart and database checks. These tests do not measure
hidden-incident generalization. Task 06 coordinates local execution and
persists usage counters. Live provider accounting remains unverified.
Task 07 owns causal verification. Task 08 owns broader evaluation.
