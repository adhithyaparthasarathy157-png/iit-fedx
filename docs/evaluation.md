# Level 1 evaluation

## Phase 4 unfamiliar evidence set

`uv run --locked python -m evaluation.phase4_benchmark` runs a separately
authored 17-case synthetic set using the existing real controller, Gateway,
assessment and replay verifier. The scorer loads answer labels only after all
runtime executions. Cases cover schema type drift, SQL parser failure,
permission denial and changes, upstream pipeline blocking, external API
throttling, expired authentication, increased nulls, configuration changes,
unrelated and causal deployments, healthy and conflicting health evidence,
insufficient evidence and an unknown error class. Detailed measurements are
saved in [phase 4 results](../evaluation/phase4/results.json). These cases are
developer-authored and visible in this repository; they are not an organizer
hidden set or an independent blind evaluation.

| Measure | Result |
| --- | ---: |
| Detection agreement | 11/17 |
| Detection macro F1 | 0.6095 |
| Exact domain set | 13/17 |
| Domain macro F1 | 0.7467 |
| Severity agreement | 9/17 |
| Primary hypothesis | 9/13 |
| Supported root cause | 0/2 |
| Verified causal links | 7/12 |
| Correctly inconclusive | 2/2 |
| Citation references resolving to retrieved evidence | 22/22 |
| Within configured investigation bounds | 17/17 |
| Adaptive steps / model calls | 0 / 0 |

The results show that the earlier offline rules did not generalize reliably to
these resource-renamed and mixed-evidence cases. Two expected schema/cloud
root causes were not verified, and the fresh schema-type change was left
inconclusive. These saved results are the earlier checkpoint. The labels and
observations remain unchanged. The fresh rechecks below followed source
selection and evidence-verification repairs. Runtime is local and illustrative;
no hosted system or external provider participated.

## 25 December 2026 recheck

The same visible datasets were rerun after the source-selection and diagnosis
repairs. Both runners use two initial reads. The evidence-driven collector
prioritizes current candidate test sources, including authorized sources the
follow-up plan did not surface as actions, then reassesses retrieved evidence.
This selection applies only to bounded initial collection. Follow-up actions
remain governed by the regular planner and controller.

| Measure | Phase 4, 2 reads | Expanded Level 1, 2 reads |
| --- | ---: | ---: |
| Detection agreement | 14/17 | 18/18 |
| Exact domain set | 15/17 | 16/18 |
| Severity agreement | 12/17 | 16/18 |
| Primary hypothesis | 11/13 | 12/14 |
| Supported root cause | 1/2 | 3/4 |
| Verified causal links | 9/12 | 11/12 |
| Citation references resolving | 31/31 | 47/47 |
| Within configured bounds | 17/17 | 18/18 |
| Adaptive steps / model calls | 2 / 0 | 2 / 0 |

No unsupported root diagnoses or unexpected causal links were emitted in either
run. The schema demo now retrieves schema snapshots and verifies the removed
`zone` column against the consumer error. The schema-type Phase 4 case still
lacks a table name in its error, so it does not support joining the type change
to the failing consumer. Scores remain limited to visible synthetic fixtures
and do not establish unfamiliar real-incident accuracy.

## Block B and C local verification

Run `uv run --locked python -m evaluation.benchmark` and
`uv run --locked python -m evaluation.level1_benchmark` separately. Both
are deterministic and offline. No model calls were made. The comparison
uses the reported autonomous A.1 baseline. The saved guided v1 results and
all original v1 labels and observations remain unchanged.

| Metric | A.1 v1 | Current v1 | Expanded |
| --- | ---: | ---: | ---: |
| Detection agreement | 24/24 | 24/24 | 18/18 |
| Detection macro F1 | 1.000 | 1.000 | 1.000 |
| Exact domain set | 15/24 | 20/24 | 16/18 |
| Severity | 24/24 | 24/24 | 16/18 |
| First hypothesis | 10/17 | 15/17 | 12/14 |
| Positive links | 2/2 | 2/2 | 12/12 |
| Identifiable originating causes | Unscored | Unscored | 4/4 |
| Claim citations resolved | 22/22 | 46/46 | 49/49 |
| Changed adaptive steps | 0/4 | 0/4 | 0/2 |
| Mean calls | 2.25 | 2.25 | 1.44 |
| Local mean time | Unrecorded | 137 ms | 136 ms |

The v1 link score uses ordered scheduler pairs only. The runner now checks
their verification status and normalizes citation list order across generated
UUIDs. All 24 repeated runs matched. No unsupported pair was emitted. All
19 eligible reports included gaps. Cases 06, 11, 17 and 22 still miss
contributor domains. In 06 and 22 the first hypothesis follows an observed
symptom over a suspected schema change. Explicit error classification and
ranking improved specificity for parser, access, network and runtime errors.

The expanded set uses the shared application with two initial reads at most.
The scorer opens the [labels](../evaluation/level1/answers.jsonl) after
running every [observation](../evaluation/level1/observations.jsonl).
Link matches require role, domain, directed resources and exact native
support IDs. The 12 targets include direct failures and two linked stages
of propagation. There were zero unsupported roots or extra multi-record links.
Citation counts cover claim references, including repeats. Resolution checks
membership in successful retrievals and cannot alone establish semantic support.

Expanded domain macro F1 was 0.6667 over the union of predicted and expected
classes. The dependency case classified the API symptom ahead of the cloud
outage. The eviction case classified infrastructure where the label specified
unknown. Both also missed the first hypothesis. The quality incident scored
low against medium and the false alarm scored unknown against low. All three
labeled inconclusive cases were correctly inconclusive. All 18 runs stayed
within the configured bounds. Only one used adaptive steps. Both reads
returned evidence without changing the controller's tracked assessment or
candidate context. The v1 clock includes fixture setup. Expanded timing
covers application entry through verification, so durations are illustrative.

During development several draft expanded labels and two observations were
changed after inspecting output. Those scores were discarded. The original
targets and negative controls were restored before scoring, with required
schema nullability, an availability target, native record IDs and four
additional cases. The same developer authored and inspected these visible
fixtures. They cannot establish blind generalization, genuine provider
performance or confidence calibration.

## Historical Task 08 and Block A results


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

The pre-A.1 suite contained 246 tests. The v1 benchmark was rerun after A.1
without modifying its saved historical result file. This latest autonomous
result used 54 tool attempts over 24 cases; its adaptive changed metric is
0/4. Eligibility is still determined by the benchmark's scored adaptive
steps, not by the targeted Block A.1 controller tests. This is not an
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

## Block A.1 controller verification

`tests/test_block_a1.py` adds 29 collected cases without changing the v1
benchmark data or historical metrics. It independently checks unsupported
evidence IDs (including revision and rationale citations), rejection and
fallback auditing, contradiction-aware revision, and bounded replanning after
empty, unavailable, timed-out and temporarily failed reads. A failed tool call
is represented as `failed` in reconstructed timelines and is not exposed as
observed evidence.

Six matched synthetic pairs exercise different mechanisms: schema versus
authorization, recovery versus upstream failure, temporal ordering, shared
versus independent dependency edges, supporting versus contradictory later
pipeline evidence, and preferred-source availability. Temporal ordering,
contradiction, and source availability each run through at least two controller
steps in at least one scenario; the dedicated schema/access revision and
source-unavailable tests also perform multiple Gateway reads. Assertions
inspect actual persisted calls and revisions, not only provider recommendations.
The test provider sees serialized context and eligible action IDs only; it is a
deterministic test double, so these results do not measure LLM quality.

These controller tests measure targeted behavior, not a population accuracy
rate. They do not change the benchmark's `changed` metric or establish a
denominator for naturally eligible adaptive steps. First-action selection,
multi-step evidence-driven replanning, contradiction revision, recovery after
source failure, rejected recommendations and repeated-read avoidance remain
separate observations. Justified unchanged decisions are not counted as
failures. The dedicated tests show that the controller can replan when a
bounded alternative is available and stop uncertainly when none remains; they
do not establish hidden-incident generalization.

## Autonomous first-read comparison

The current code path was rerun with the same 24 visible v1 source cases, but
with each fixture's stored read list withheld from runtime. Its measured
overall counts were: detection 24/24, exact domains 15/24, severity 24/24,
hypothesis recall 13/19, top hypothesis 10/17, causal links 2/2, unsupported
links 0/2, evidence citations 22/22, bounded 24/24, repeated 24/24, and changed
adaptive steps 0/0. It used 50 tool attempts over 24 cases. The 2 positive
causal cases remain scheduler prerequisite cases. These scores are not directly
comparable with guided v1. Initial selection is evidence-aware and deterministic,
bounded to five reads, and has no model-driven follow-up. The zero changed-step
denominator means the autonomous run did not produce eligible adaptive steps;
it is not evidence that replanning is effective.
# Independently authored competition cases

An independent worker authored 16 unfamiliar Level 1 observations and a
separate answer key before reviewing implementation-specific diagnosis rules.
The observations and labels are in `evaluation/competition/`. The runner uses
the application composition `investigate_incident` with temporary SQLite
stores, one initial catalog read and bounded controller follow-up reads. It
completes every execution before opening the answer key. Only observation
timestamps were aligned to the scorer's documented policy window; the original
answer labels were retained. Causal evidence IDs are compared as sets because
their ordering has no semantic meaning.

| Metric | Final result |
| --- | ---: |
| Detection agreement / macro F1 | 14/16 / 0.5556 |
| Exact failure domains / macro F1 | 15/16 / 0.8000 |
| Severity agreement | 14/16 |
| Top hypothesis | 11/12 |
| Expected root causes | 2/2 |
| Expected verified causal links | 9/11 |
| Unsupported root diagnoses / unexpected links | 0 / 0 |
| Correctly inconclusive | 2/2 |
| Valid cited references | 32/32 |
| Bounded investigations | 16/16 |
| Adaptive cases / steps | 5/16 / 8 |
| Adaptive steps with evidence / changed plans | 7/8 / 8/8 |
| Persisted hypothesis lifecycle events | 24 total: 21 candidate evaluations, 3 no-candidate outcomes |
| Average total tool calls | 1.50 |
| Model calls | 0 |

The two detection and severity misses are cases labeled false alarm from one
earlier healthy check and one successful run without a recorded preceding
alert or failure. The available records do not establish those expected labels,
so NEXUS abstains. One exact-domain miss remains on the stale approval revision
case: the generic classifier reports configuration while the answer key labels
application code. Root and causal coverage improved on both root-labeled
cases. This visible synthetic set is not an organizer-held or blind test; it
does not measure Level 2 recommendation quality or external-provider
performance.
