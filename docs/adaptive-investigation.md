# Task 06 · Adaptive investigation

Run `python -m app.demo_investigation` in the project environment. The example
uses temporary billing exports. One failed quality check leads to a failed
pipeline read. Two earlier column snapshots introduce a contract hypothesis.
Only then does the repository become relevant. Its empty result leaves three
possible mechanisms and stops the run with uncertainty.

## Trusted entry points

Call `investigate(state, store, gateway, initial, limits)` from
`app.workflow.controller`. Use the original quiescent context and the latest
saved Task 05 InvestigationPlan. It contains the assessment and policy.
Limits are optional. The result is a Checkpoint. Retrieve the latest plan with
`store.get_plan(result.investigation_id, result.plan_id)`. Use the plan for
assessment and candidate state. The original shared state tracks retrieval
history and counters. No diagnosis or verified causal link is published.

1. Verify the saved plan and recompute it from the scoped gateway options,
   signal and SQLite facts. Ignore generated IDs and creation times when
   comparing the new proposal. Require the saved request itself to match.
2. Choose the first ranked action. Reject repeated IDs and previously read
   aliases for this resource. Reserve its request ID and charge an iteration.
3. Pass that exact request with a bounded page size through Gateway.execute.
   It rechecks the registry, resource, parameters, deadline and capacity.
   No adapter, model or network client is invoked directly by the controller.
4. Check the result against the audit and rebuild the plan from persisted
   evidence. A new domain, changed domain evidence, changed incident status or
   new candidate context counts as progress. The cutoff stays fixed for replay.
5. Commit the next plan and step together. Reevaluate eligibility before
   dispatch. Never execute the remainder of an old plan.

## Limits and outcomes

Limits defaults are 12 iterations, 40 total tool attempts including prior
collection, one attempt per read, 900 seconds and 256 distinct facts.
A zero action allowance disables reads. State and gateway ceilings still apply.
Retrieval is capped at 100 rows per action and the remaining space under
Task 04's 256-call, 256-fact and 4096-reference bounds. Byte and timeout
limits remain gateway responsibilities. A monotonic deadline bounds live
execution. A UTC expiry preserves elapsed time across a trusted local restart.

| Outcome | Decision |
| --- | --- |
| completed | Existing evidence establishes a false alarm. Only triage is resolved. |
| uncertain | Insufficient evidence, no supported candidate, no eligible source, depleted budget, deadline, unavailable source, low value or human input needed. |
| interrupted | Authorization failure, timeout, invalid response, execution error or a reserved request whose outcome is unknown. |

A partial read preserves valid observations and stops for review. An invalid
row also flags an invalid response. After a non-informative success, allow
at most one further check if it distinguishes candidates or checks pipeline,
quality, cloud health or schema directly. Never retry failed aliases.
A disputed case with no distinguishing option can require human input.
No existing contract establishes sufficient evidence for a verified cause.
Neither high confidence nor exhaustion counts as diagnosis.

## Local recovery

Back up persistent databases before opening with v3. Exact v1 and v2 schemas
upgrade transactionally. The append-only checkpoints table links each revision
to a saved plan. Each step references its request, gateway call, tool, evidence
and before/after plan IDs. The journal records counts, current policy via the
plan, resource scope fingerprint, signal fingerprint, history fingerprint and
deadline. It avoids raw signal text. Integrity digests detect accidental changes.
They cannot authenticate a malicious database writer.

After stopping the original worker, reopen SQLiteStore and call
`resume(store, investigation_id, signal, registry, resources, settings)` with
the original trusted signal, same registration versions, resource scope and
authorized stable exports. Do not start a new gateway for an existing ID.
The controller restores verified history and remaining limits. A terminal
run returns its outcome. A pending request with one matching audited call
is reconciled without dispatch. Without that call, the result remains
interrupted and needs investigation by a human. A stale writer, inconsistent
plan, altered scope or changed history raises ValueError before further reads.
A database write error rolls back the affected transaction and propagates
to the trusted caller. Reopen after storage recovery and inspect the last
durable checkpoint. If no checkpoint was created, no controller read began.

SQLite serializes checkpoint claims using BEGIN IMMEDIATE and comparison
against the prior revision, latest plan and call count. The gateway rejects
overlapping ownership. A competing restart can observe an in-flight marker
or lose the revision race. It must never retry an ambiguous read. This is a
single-machine design. It assumes trusted local storage, a reliable clock,
stable registry implementations and no out-of-band state mutations.
A timed-out worker can still occupy a slot. Validation and commits may
finish after expiry. No remediation or live provider calls are available.

## Verification

Run `pytest tests/test_controller.py` for adaptive selection, resource and time
limits, failed and conflicting reads, injection-like text, interrupted writes,
concurrent recovery, scoped ownership and SQLite consistency. See the
[requirements register](requirements-traceability.md) for organizer scope.
The offline tests cannot establish real-world coverage or hidden-case accuracy.
