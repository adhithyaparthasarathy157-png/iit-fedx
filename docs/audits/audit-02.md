# Audit 02 — Offline adapters and incident assessment

23 December 2026. Conditional engineering pass. Task 05 can begin with the
provisional policies below. The organizer statement, official Level 1 and 2
rules, categories, severity rubric, scoring and submission criteria were
absent from the authorized workspace. No competition compliance claim follows.
See [plan and requirement ownership](../requirements-traceability.md).

## Scope and recovery

Starting master 647d2f9a85e1d2051211ec056a70e504e16079cf had 10 modified
and 24 untracked project files, none staged. The local .git/pre-audit02.tar
contains all 80 tracked and relevant untracked files. Verified archive names
and every extracted byte against the pre-edit tree. Extract into a separate
directory for comparison. Earlier archives remain intact. No caches, keys,
real environment files or runtime databases were selected.

The Codex catalog exposed 80 global entries, consistent with the directory
count. Built-ins and Google and LangChain skills were discoverable. Applied
previously inspected karpathy-guidelines for focused repairs and local-custom
skills software-architecture and agent-engineering for the gateway boundary,
secure-coding and observability for redaction and inert data, sqlite for
ownership and rollback, time-series and ml-validation for event windows and
test separation, testing-debugging for reproductions, dependency-audit for
local package checks and git-github for preservation and staging. No cloud
troubleshooting, installer, model service or new MCP integration was needed.

## Findings register

The initial audit regression run returned 9 failed and 2 passed. The named
tests below in tests/test_audit02.py reproduce the actual pre-repair results
and now pass. All nine were repaired. Seven high, two medium, zero critical.
Severity reflects effects within the supported local workflow.

| ID | Severity | Component and reproduction | Observed cause | Expected behavior and verified repair |
| --- | --- | --- | --- | --- |
| A02-001 | High | assessment/models.py Assessment.state_update, test_domains_and_transforms | Missing failure_domains key because only the enum existed | Emit evidence-linked, provisional domain candidates and a distinct state list |
| A02-002 | High | assessment/engine.py assess, test_mismatched_service | Unrelated outage confirmed an alert because only healthy readings checked service | Filter explicit service scope both ways |
| A02-003 | High | assess, test_incomplete_alert_coverage | One recovered metric dismissed two alerted names via a shared boolean | Require coverage of every named metric for metric dismissal |
| A02-004 | High | evidence/models.py EvidenceRecord.from_retrieval, test_authorization_masking_preserves_json | Header masking consumed serialized fields and hid a pipeline failure | Sanitize structured values and serialize valid JSON |
| A02-005 | Medium | adapters/models.py instant, test_invalid_offset | Offset minute 60 was normalized and a bad row confirmed an outage | Validate timestamp syntax and offset boundaries before conversion |
| A02-006 | Medium | assessment/engine.py collect, test_stale_snapshot_still_checks_integrity | Stale signal returned before a damaged fact was checked | Verify persisted facts before filtering stale signals |
| A02-007 | High | assess, test_persistent_outage_survives_earlier_isolated_reading | Earlier gap reduced a critical outage to high because all samples had to be continuous | Evaluate consecutive runs independently and retain demonstrated peak |
| A02-008 | High | assess, test_disputed_channel_does_not_erase_independent_failure | Global conflict vetoed a separate pipeline failure | Retain independent impact, exclude disputed impact and reduce certainty |
| A02-009 | High | collect, test_changed_native_event_is_not_persistence | Three versions of one event counted as sustained impact | Preserve all facts and flag ambiguous revisions without counting them as independent events |

## Verification

Windows Python 3.11.16, uv 0.12.8, SQLite 3.53.1. Commands used
`uv --cache-dir .uv-cache --offline` followed by the arguments below.
No package upgrades. LangGraph and NetworkX retained for planned work.
No coverage package was available and no remote advisory scan ran.

| Check | Initial | Final |
| --- | --- | --- |
| lock --check and sync --locked --all-groups | 60 resolved, 56 checked | Same |
| pip check | All installed packages are compatible | Same |
| run --locked ruff check . | All checks passed | All checks passed |
| run --locked pytest -ra | 86 passed in 8.05s | 111 passed in 9.61s, no skips |
| run --locked python -m app.demo | 4 calls, 3 facts, 3 references, 2 occurrences | Same masked log |
| run --locked python -m app.demo_adapters | 13 calls, 19 facts, 19 references, 2 log occurrences | Same, chronological, archive unavailable |
| run --locked python -m app.demo_assessment | confirmed medium, false_alarm unknown, inconclusive unknown | Same with data_pipeline, empty, empty domain lists |
| TestClient, SQLite integrity and foreign_key_check in pytest | 200, ok, zero violations | Same |
| git diff --check | Clean except line-ending notices | Same |

Final Uvicorn loopback GET /health returned 200, status ok and version
0.1.0. Server shut down. docker compose config --quiet succeeded with
sandbox config warnings. Docker Desktop Linux engine pipe unavailable
outside sandbox too. Container build and health remain unverified.

Audit 01 A01–A10 regressions passed for schema drift, fact identity,
state and claim links, call validity, redaction, provider and settings
errors, fixture isolation and capacity. A11 exclusions matched sample key,
archive and credentials paths. A12 direct Pydantic declaration and lock remain.
Tests include rollback, audit-only fallback, total failure, reopening,
shared-file writers, timeouts, capacity, late results and fake output errors.
The sequential LangGraph probe exercises state transfer only.

## Adapter and security evidence

test_all_categories_mixed_missing_and_unauthorized counted 34 sample rows,
then exercised logs, metrics, schema, pipelines, repository, configuration,
dependencies, cloud, quality and incidents separately through the gateway.
Each retained a valid observation beside an invalid row, denied an external
alias, verified persisted origin after reopening and reported a removed file.
test_loader_delimiters_pages_and_encoding checked duplicate CSV headers,
broken quoting, invalid UTF-8, excessive depth and equal-time pagination
across invalid rows. Existing adapter tests cover filters, BOM, envelopes,
JSONL, mapping, changing exports, native and fallback IDs, cycles and limits.
test_synthetic_secret_shapes checked representative credentials and email.
test_mapped_metric_and_unsupported_domain_reference checked trusted metric
mapping and rejection of a forged supporting ID.

A real Windows junction outside the test root was rejected. Creating a
symbolic link was unavailable under Windows privilege error 1314. Simulated
resolved-path escape passed. Trusted read-only roots remain necessary for
hard links and concurrent replacement. Regex masking is incomplete. Digests
do not authenticate the source. No model calls occurred in assessment and
inert-text tests cannot establish future live-model prompt security.

## Independent provisional evaluation

tests/test_audit02_cases.py supplied twelve fresh combinations after repairs.
Only observations entered temporary exports. Labels stayed in the test code.
Each investigation repeated retrieval. The separate 13 regression tests
were development cases and are excluded from scoring. The twelve passed on
first execution. These deliberately constructed cases are regression evidence,
not a representative sample, calibrated model or permanent holdout.

| Expected / observed | Confirmed | False alarm | Inconclusive |
| --- | ---: | ---: | ---: |
| Confirmed | 5 | 0 | 0 |
| False alarm | 0 | 2 | 0 |
| Inconclusive | 0 | 0 | 5 |

Status, severity and exact domain sets matched in 12/12 each. No cited ID
outside the investigation was observed. False alarms had opposing references
in 2/2. All five inconclusive cases reported low confidence and gaps.
The missing source blocked dismissal and the disputed health case retained
both sides at low domain confidence. One low quality failure, two medium
disruptions, one high repeated failure and one critical recovered outage
exercised peak severity. Seven outcomes had unknown severity. Expected
domains included quality twice, pipeline twice and cloud service twice,
including one multi-domain case and a disputed candidate. Seven cases had
no inferred domain. A sustained metric alone lacks a domain without mapping.
Contextual revisions, historical text, unrelated resources, out-of-window
health checks and error clusters do not alone establish impact.

## Decisions and remaining work

Highest independently observed impact is retained for the signal resource.
This provisional scale does not establish business loss or downstream reach.
Confidence remains ordinal. Missing correlation cannot prove independence.
Exact unit and label grouping, finite bounds, equal-time conflicts, gap
limits, zero variance and short histories are covered. Range comparisons
are descriptive and outlier sensitive. Replay callers must prevent access
to later-acquired information. Stable exports are required across pages.

Task 05 can consume candidates, opposing IDs and gaps without treating them
as causal findings. Task 06 owns snapshot coordination, restart budgets,
adaptive choice and model limits. Current workers can outlive deadlines.
Task 07 owns multi-resource tracing, timelines and causal verification.
Task 08 owns independent scoring, privacy and reliability testing including
hostile model inputs. Task 09 owns authenticated intake and UI. Task 10
must reconcile organizer rules before submission. See the linked roadmap
for all five reviews. No later stage was implemented.

AUDIT 02 CONDITIONAL PASS — ENGINEERING READY, REQUIREMENTS VERIFICATION PENDING.
