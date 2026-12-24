# Task 08 · Offline benchmark v1

Block A adds a separate integrated adaptive suite in
`tests/test_runtime_reasoning.py`; it does not overwrite v1 benchmark results.
The suite currently has six synthetic evidence pairs (12 controller runs)
with matching signal shape and different log evidence. It counts an eligible
model-selected action only when its ID comes from the generated context and
the controller subsequently executes through Gateway. It also tests live
timeline/dependency context references and generated provisional hypotheses.
These test fixtures and the visible v1 data are not a blind or independently
labeled competition set; simulated provider behavior is not an LLM score.

In the focused suite, six pairs produced 12 eligible decisions and 12
different evidence-selected reads: pipeline evidence selected `pipelines`,
while schema evidence selected `schema`. Both sources returned successfully
through the read-only Gateway. The suite also includes two relation-context
checks (timeline and dependency); these confirm that evidence IDs are attached
to relevant actions, while runtime selection is separately exercised by the
integrated simulated provider. No incorrect pair decision or repeated source
read was observed in these bounded one-step paired runs. Contradiction-aware
revision is implemented in the runtime contract but is not covered by a
dedicated scenario in this suite.

The complete suite after Block A contains 246 tests. The v1 benchmark was
rerun without modifying its saved historical result file. Its current
autonomous result used 52 tool attempts over 24 cases; its adaptive changed
metric is 0/2, reflecting two eligible steps in this run. This is not an
adaptive-model evaluation because the benchmark uses no reasoning provider.

From the project root run `python -m evaluation.benchmark` with the project
environment. The JSON on stdout contains configuration, per-case measurements
and counts. Compare with [saved results](../evaluation/v1/results.json).
The [observations](../evaluation/v1/observations.jsonl) and
[answer key](../evaluation/v1/answers.jsonl) are synthetic. Each fixture is
an independent case. Seven development, eight validation and nine held-out
cases differ in mechanism or evidence combination. The held-out split is
visible in this repository. It is a regression set after this run, not an
organizer test or a blind, independently authored sample.

## Execution

The retained v1 dataset contains historical `reads` fields, but the current
runner does not pass them to runtime. It supplies source observations and
intake metadata into temporary exports; initial operations are selected from
the registered catalog. Case IDs, split names and expected
answers stay outside the gateway. It opens the scoring key only after both
runs for every case. Each run starts in a fresh directory and uses the real
catalog, gateway, SQLite, assessment, planner, controller and report replay.
The temporary stores are discarded after integrity and foreign-key checks.
Saved JSON keeps source-native fixture IDs instead of unstable UUIDs.
Missing inputs and malformed observations remain distinct from healthy data.

The evaluation clock is fixed at 11:03 UTC on 1 April 2026, three minutes
after intake. The trusted cloud probe and queue limit of 80 jobs are shared
across cases. No provider, model, prompt, seed or network service is used.
Saved v1 results are historical guided results; the current command is an
unguided information condition and its measurements must be reported
separately. This work does not replace `evaluation/v1/results.json` with
autonomous scores.
The controller allows four iterations, eight total attempts, 32 facts and
60 seconds. Durations cover first-run fixture setup through replay verification,
excluding the second run, integrity queries, scoring and cleanup. Repeat checks
ignore elapsed time and compare normalized outputs including ordering,
citations and actions. These measurements do not represent service latency.

## Metric definitions and results

Each pair in the JSON is numerator and denominator. A zero denominator means
no eligible observations. Counts avoid precision claims on small samples.

| Metric | Overall | Held out | Denominator and interpretation |
| --- | --- | --- | --- |
| detection | 24/24 | 9/9 | Exact confirmed, false alarm or inconclusive status per case |
| false_positive | 0/3 | 0/1 | Confirmations among labeled false alarms |
| missed_incident | 0/16 | 0/6 | Any non-confirmation among labeled incidents, including abstention |
| domains | 15/24 | 6/9 | Exact assessment domain set including empty sets |
| severity | 24/24 | 9/9 | Exact severity per case including unknown |
| hypothesis_recall | 13/19 | 6/8 | Expected mechanisms represented among candidates, per target |
| top | 10/17 | 4/6 | First candidate matches labeled primary, where specified |
| cause | 2/2 | 1/1 | Correct ordered triggering and blocked native evidence IDs on labeled positive cases |
| link_decision | 24/24 | 9/9 | Correct ordered pair or correct absence of any verified link |
| unsupported | 0/2 | 0/1 | Wrong pairs among emitted verified links |
| abstention | 22/22 | 8/8 | No mechanism asserted when no unique pair was justified |
| missing | 19/19 | 7/7 | At least one gap on non-false-alarm cases without a verifiable pair |
| citations | 22/22 | 10/10 | Candidate claims with nonempty support resolvable in their own store |
| changed | 3/8 | 2/4 | Historical guided baseline: adaptive steps changing domains, outcome or candidate context |
| tool_attempts | 50/24 | 21/9 | Total charged attempts including initial collection divided by cases |
| bounded | 24/24 | 9/9 | Observed iterations, attempts, elapsed time, call duration, facts and model use within limits |
| repeated | 24/24 | 9/9 | Equal normalized outputs on the second execution |

Domain labels include contributor classes that the assessment does not
necessarily infer. Cases 07, 08, 10, 14 and 19 illustrate SQL, permissions,
connectivity, code and rate-limit clues remaining generic pipeline symptoms.
Some schema clues surface as hypotheses only. The held-out split also tests
a timed-out prerequisite with topology, compound cloud and quality effects,
a successful retry, an unfamiliar partition symptom, ambiguous fan-in and
stale or missing inputs. Cases 17, 19 and 22 miss exact domain sets.

Only two cases have sufficient structured evidence to score a positive
proximate cause. Both use the same scheduler semantics. The other 22 reward
abstention. Link-decision agreement is dominated by negatives. Citation
resolution does not establish semantic correctness. Gap presence does not
score gap usefulness. Changed evidence is a proxy for investigation value.
Validation has zero adaptive steps. Synthetic labels, tiny denominators and
shared rule assumptions preclude calibrated or hidden-case accuracy claims.
Use an independently labeled, broader blind split before assessing readiness.

## Autonomous first-read comparison

The current code path was rerun with the same 24 visible v1 source cases, but
with each fixture's stored read list withheld from runtime. Its measured
overall counts were: detection 24/24, exact domains 15/24, severity 24/24,
hypothesis recall 13/19, top hypothesis 10/17, causal links 2/2, unsupported
links 0/2, evidence citations 22/22, bounded 24/24, repeated 24/24, and changed
adaptive steps 0/0. It used 50 tool attempts over 24 cases. The 2 positive
causal cases remain scheduler prerequisite cases. These scores are not directly
comparable with guided v1: the current scan uses a fixed maximum of five
initial sources and has no model-driven follow-up. The zero changed-step
denominator means the autonomous run did not produce eligible adaptive steps;
it is not evidence that replanning is effective.
