# Audit 03 — Tasks 05 and 06

This is an internal engineering audit performed in this change. It is not an
independent external review. Findings below were reproduced against the current
branch and baseline tests before the fixes were made.

## Findings

| ID | Severity | Finding and evidence | Repair or disposition | Regression evidence |
| --- | --- | --- | --- | --- |
| A03-01 | HIGH, repaired | The controller required a persisted plan before the first read. Empty-state planning produced no candidate, so a single abnormal signal could not autonomously bootstrap. The benchmark avoided this by supplying `case.reads`. | Added bounded catalog-driven initial discovery using the signal resource and policy time window. The benchmark no longer passes `case.reads` to runtime. | `evaluation.benchmark` and `app.demo_autonomous`; `tests/test_benchmark.py`. |
| A03-02 | HIGH, open | Candidate generation and scoring remain deterministic domain rules in `app/hypotheses/planner.py`. Unknown incident mechanisms generally receive generic candidates; no model proposes novel explanations or revises them. | Retain deterministic decisions as safe defaults. The new provider transport is not yet connected to hypothesis generation or action selection. | Provider transport contract tests pass; this does not verify agent-level reasoning. |
| A03-03 | MEDIUM, open | Controller plans and SQLite checkpoints enforce bounds and recovery, but provider calls are not part of the loop, and the initial source scan uses a fixed generic ordering. | Keep the custom controller: existing checkpoint, no-replay, gateway and recovery invariants are material and a LangGraph rewrite would not close the model integration gap. | Existing controller/recovery suite and autonomous demo. |
| A03-04 | HIGH, partly repaired | The old benchmark runtime received scenario-selected initial read operations. These values could guide investigation. | Runtime no longer receives the reads list. `prepare(..., reads=...)` remains available to demonstrations and component tests only. Source availability is still scenario-defined and synthetic. | Benchmark run and test ensure the retained historical result file is not overwritten. |
| A03-05 | MEDIUM, open | Planner and controller budgets bound tool attempts, iterations, records and time. Model usage is accounted for only by a direct review helper; the primary loop makes zero model calls. | Added provider call timeout, bounded retry, response size and output-token limits at the transport. Runtime model-call and input-token budget integration remains open. | Provider contract tests use synthetic responses; no external request was made. |
| A03-06 | MEDIUM, open | Existing evidence ownership, gateway authorization, provenance and recovery checks are strong local boundaries. Provider/model output is not yet used as a decision and therefore has no end-to-end prompt-injection evaluation. | Provider remains tool-free and validates typed output. Complete agent-level hostile-evidence testing when integrating it into the planner. | Existing privacy and controller suites; provider schema rejection test. |

## Recovery and architecture review

The SQLite checkpoint records plan, signal, scope, call history, usage and
pending action. Recovery verifies those digests and reconciles a call that
completed after interruption rather than replaying it. The local custom
controller is therefore an acceptable design choice for this checkpoint; no
duplicate LangGraph controller was introduced. The source selection bootstrap
uses the existing Gateway and does not gain an execution capability.

## Result

Task 05/06 behavior is partially verified. A single-signal first collection is
now possible, and the existing deterministic workflow remains bounded. Dynamic
model-generated hypotheses, AI-guided replanning, model-call accounting inside
the controller, and evaluation on novel incidents remain incomplete.
