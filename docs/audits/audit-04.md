# Audit 04 — Tasks 07 and 08

This internal audit was performed in this change. It is not an independent
external review. The benchmark fixtures and expected answers are synthetic and
repository-visible.

## Findings

| ID | Severity | Finding and evidence | Repair or disposition | Verification |
| --- | --- | --- | --- | --- |
| A04-01 | HIGH, open | `app/workflow/diagnose.py::_links` verifies only a unique scheduler prerequisite edge within one execution. Other failure domains cannot become verified causal claims. | Preserve the conservative behavior. Do not generalize by adding incident-keyword answers. A composable causal validator and positive evidence for other domains are still required. | Existing diagnosis replay, contradiction, and provenance tests. |
| A04-02 | HIGH, partly repaired | v1 has 24 visible synthetic scenarios and only two positive causal cases, both using scheduler semantics. Its original observations include read hints. | Keep `evaluation/v1/results.json` unchanged as historical guided baseline. The current runner no longer sends the hints to runtime. No expanded, independent v2 set was created. | `tests/test_benchmark.py` verifies historical v1 is retained and that autonomous runs remain bounded/repeatable. |
| A04-03 | HIGH, open | Held-out cases are public and share mechanisms and construction with development data; they are not blind. | Documented as visible synthetic regression data. No hidden/organizer accuracy claim is made. | Existing dataset separation test. |
| A04-04 | MEDIUM, open | Timeline replay orders evidence and labels event/collection time, but source-clock quality and correlation are not fully modeled. Dependency topology is recorded; it is not causal proof by itself. | Keep provenance and uncertainty language; further clock uncertainty and multihop causal tests are required. | `tests/test_diagnosis.py`, report replay tests, and the loopback service demo. |
| A04-05 | MEDIUM, open | Report citations are checked for ownership and replay consistency, but semantic relevance verification is rule-specific and narrow. | Do not treat citation existence as semantic support. Broader claim-evidence predicates remain open. | Diagnosis replay and invalid-reference tests. |
| A04-06 | LOW, repaired | Repository-wide Ruff format check identified an older Python block in `docs/data-source-adapters.md`. | Formatted the example without changing behavior. | `ruff format --check .`. |

## Benchmark interpretation

The saved v1 results remain the historical guided baseline. The new execution
condition uses the same 24 source fixtures but no scenario read sequence. It is
not a same-information comparison: the initial autonomous scan is bounded and
the existing planner may have no eligible follow-up action once an operation
has been read. Results must be reported separately. No genuine model evaluation
was run, and no cost or model-token value is inferred.

## Result

Task 07/08 provide bounded evidence replay, local timeline reconstruction,
dependency context and a conservative scheduler-specific causal verifier.
Generalized diagnosis, larger independent evaluation, calibration and live
service integration remain open.
