# Requirements traceability

## Continuation verification addendum — 26 December 2026

This addendum records the remaining engineering task results and supersedes
older status statements below where they disagree. It does not claim organizer
or production verification.

| Requirement | Implementation / evidence | Result and limitation |
| --- | --- | --- |
| Portable controlled live demo | `scripts/start_controlled_demo.py`; `output/portable-demo-delivery/`; `docs/submission/live-demo-three-minute.md` | **PASS, local synthetic workload.** Launched with `.venv\Scripts\python.exe scripts\start_controlled_demo.py --port 8021 --workdir output\portable-demo-delivery`; health returned `ok`; separate processor ran baseline, schema change and failed query; a scoped read-only investigation generated evidence-backed diagnosis and a pending package. Operational DB SHA-256 remained `851c98f44a51c94751ed1d2d87d7ac59f1bdce18cb35bacf6ef4c5278dc56de3`. No human decision was recorded. The launcher wrote `output/portable-demo-delivery/run-summary.json` from its actual API results. |
| Professional UI across major screens | `frontend/src/`; `output/playwright/ui-*.png`; browser capture and Level 2 journey | **PASS for implemented screens and checked widths.** Dashboard, new investigation, overview, workflow replay, evidence, timeline, dependencies, hypotheses, activity, remediation and approval package were captured. Overview horizontal overflow check passed at 1920x1080, 1440x900, 1366x768, 1280x720, 768x1024 and 390x844. The controlled workload has no dependency edge, so its graph shows the accurate empty state; a separate built-in schema fixture supplies the topology screenshot. Full accessibility audit remains unverified. |
| Interactive replay and evidence | `frontend/src/workspace.tsx`; `output/playwright/ui-workflow.png`, `ui-evidence.png`, `ui-timeline.png` | **PASS.** Replay is grouped by recorded phases with play/step controls; evidence is searchable/filterable with stable citation labels and human-readable event times. The displayed workflow is persisted history and does not execute tools again. |
| Human approval package | `frontend/src/level2.tsx`; `frontend/tests/level2.mjs`; `output/playwright/ui-approval-document.png` | **PASS.** Package generation is explicit; risk, impact, validation, rollback, cited evidence and decision/version history are visible. Browser review, export, revision, stale-version and replay checks passed. The live package remains `pending_review` with no decision. |
| Reasoning provenance | `frontend/src/workspace.tsx`, `frontend/src/main.tsx`, `frontend/src/pages.tsx`, exports and report execution records | **PASS for local deterministic run.** Report, replay, trace, export, runtime status and setup copy distinguish selected/requested mode or provider configuration from recorded model requests, responses and fallback events. The controlled run used rules-based deterministic reasoning, zero model calls and no provider request. Genuine external AI participation remains **unverified**; no credentials were accessed. |
| Independent adversarial evaluation | `evaluation/adversarial20/observations.jsonl`, `answers.jsonl`, `results.json` | **PASS, 25 visible synthetic cases.** Detection 25/25; exact domain 25/25; severity 25/25; top hypothesis 22/22; expected root 4/4; verified causal link 5/5; citations 61/61; bounded 25/25; unsupported root diagnoses 0; model calls 0. This set is locally authored and not blind or organizer-held. |
| Current focused regression and quality checks | `tests/test_diagnosis.py`, `tests/test_controller.py`, `tests/test_runtime_reasoning.py`; Ruff | **PASS.** Focused Python checks 86 passed; `ruff check app tests examples evaluation` and `ruff format --check app tests examples evaluation` passed. TypeScript check, Vite build and Level 2 browser journey passed. The earlier complete suite result was 342 passed; it was not repeated during this UI-only continuation. |
| Submission source and screenshots | `docs/submission/presentation-source.md`, `docs/submission/screenshots/`, `output/playwright/` | **PASS with limits.** Editable 12-slide source is complete with content, visual directions and speaker notes. Updated screenshots are retained in `output/playwright/`; see submission checklist. No rendered PPTX is included. |
| Operational / production boundaries | launcher output and gateway safety tests | NEXUS does not write to the investigated operational SQLite database. The demo uses generated local telemetry, not a production connector. Docker execution, production integrations, blind evaluation, full accessibility and external AI participation remain unverified. |

The previous task's verification history and broader requirement mapping follow.

See [Block B and C verification](#block-b-and-c-verification) for the current checkpoint.

| Hackathon requirement | Planned component | Status through Task 04 | Test coverage |
| --- | --- | --- | --- |
| Abnormal signal ingestion | `AbnormalSignal` | Implemented | valid, invalid, timezone tests |
| Incident and severity status | enums/state/report and assessment | Implemented offline | test_multiple_independent_impacts_and_roundtrip |
| Failure-domain classification | `DomainAssessment` | Partial, provisional runtime mapping | test_domains_and_transforms |
| Evidence provenance and integrity | `EvidenceRecord` | Implemented as contract | immutable/hash/JSON tests |
| Competing hypotheses | `Hypothesis` | Implemented as contract | contradictory-evidence test |
| Timeline reconstruction | `TimelineEvent` | Contract implemented | report serialization |
| Dependency tracing | dependency models | Contract implemented | direction and report test |
| Causal diagnosis | diagnosis models | Contract implemented | inconclusive report test |
| Budgeted agent loop | `InvestigationBudget`, state | Tool and elapsed limits enforced, graph and model limits pending | test_deadlines, test_concurrent_and_isolated |
| Tool/model audit tracking | `ToolCallRecord`, usage | Contract implemented | model serialization via state/report |
| Read-only access | `ReadOnlyToolPolicy` | Implemented | rejection tests |
| Redaction and safe logs | redaction utilities/log setup | Initial implementation | redaction tests |
| Provider-independent LLM | protocol + fake | Implemented | deterministic fake tests |
| FastAPI entry point | health-only app | Implemented | TestClient health test |
| Retrieval/connectors | catalog, registry, gateway, SQLite | Fixtures and ten offline categories implemented, live adapters pending | test_offline_demo, test_adapters_demo |
| Incident detection engine | deterministic assessment | Offline rules | tests/test_assessment.py |
| Root-cause engine | causal evaluation nodes | Planned | Not applicable yet |
| Remediation | separate Level 2 workflow | Explicitly out of scope | Not applicable |

## Task 02 verification

Tests in tests/test_pipeline.py use temporary databases.

| Requirement | Implementation | Tests | Outstanding |
| --- | --- | --- | --- |
| Trusted registration and exact scopes | registry and gateway | test_registry, test_denials_are_audited | Live connector permissions |
| Validated results and failure accounting | gateway | test_failures_and_empty, test_deadlines | Native cancellation |
| Sanitization and immutable provenance | evidence models and redaction | test_nested_security, test_redaction | Connector-specific collection policies |
| Atomic persistence, filtering and occurrence history | SQLiteStore | test_transaction_failure, test_facts_and_occurrences | Migration and recovery |
| State updates and reopening | app.demo | test_offline_demo | Workflow integration |
| Hidden incident generalization | future evaluation suite | No incident scoring yet | Held-out tasks and adversarial evaluation |

## Audit 01

| Boundary | Verification | Pending |
| --- | --- | --- |
| State and claims | test_state_cross_checks, test_verified_diagnosis_requires_verified_links, test_graph_updates_preserve_history | Real workflow and store-backed claim verification |
| Schema and identity | test_incompatible_schema_preserved, test_store_checks_identity_and_reuse, test_history_checks_occurrences | Authenticated provenance |
| Budgets and isolation | test_late_results_never_publish, test_saturated_readers_reject_new_work, test_shared_database_and_distinct_resources | Native cancellation and recovery |
| Error privacy | test_secondary_redaction, test_invalid_environment_is_private, test_invalid_provider_payload_is_private, test_total_store_outage | Field-specific production controls |

See the [audit register](audits/audit-01.md) for the verification scope.
Level 1 incident reasoning and evaluation remain pending.

## Task 03 verification

The [adapter guide](data-source-adapters.md) maps the ten schemas to the
sample exports. Tests in `tests/test_adapters.py` use local synthetic data.

| Requirement | Verification |
| --- | --- |
| Authorized sources and resources | test_manifest_boundaries, test_redirect_after_registration, test_access_and_filters |
| JSON, JSONL, CSV and malformed rows | test_single_object_projection, test_partial_rows_and_naive_time, test_csv_numbers_and_timezone, test_wide_row_cannot_suppress_valid_observation |
| Logs, pagination, native and fallback IDs | test_log_pages_identity_and_inert_text, test_stable_native_and_versioned_fallback |
| Metrics, schemas and pipeline runs | test_metrics_versions_and_runs |
| Repository, configuration, cloud, quality and historical context | test_changes_cloud_quality_and_history |
| Directed relationships and cycles | test_direct_edges_cycles_and_duplicates |
| Input, result, budget and time bounds | test_malformed_input_and_limits, test_independent_source_ids_and_shared_budget, test_cooperative_deadline |
| Multi-source transactional retrieval and reopen | test_adapters_demo |

## Task 04 alignment

Sources are the supplied Task 01 project context and requirements, the project
architecture, Audit 01 and the Task 04 brief. No organizer-issued statement,
severity rubric or numbered future roadmap was found in the workspace.
No conflict with the available Level 1 requirements was identified. The
project retains its documented Python 3.11 exception. Competition compliance
and accuracy on unseen incidents remain unverified.

| Requirement | Existing foundation | Task 04 contribution and acceptance | Remaining work |
| --- | --- | --- | --- |
| Real incident and false alarm detection | Signal and status contracts | Distinguish supported, contradicted and insufficient observations in the offline demo | Evaluate hidden scenarios later |
| Severity and uncertainty | Severity and confidence enums | Separate observed and potential impact and retain gaps under partial retrieval | Validate policy against organizer rubric |
| Trusted evidence and audit | Gateway, adapters and SQLite | Verify persisted calls, reject foreign references and deduplicate evidence | Integrate with future bounded workflow |
| Autonomous investigation and causal chains | Hypothesis and report contracts | Provide typed findings and suggested collection without asserting causes | Tasks 05–08 planning, diagnosis and evaluation, sequence unverified |
| Read-only investigation | Scoped tools and masking | No new source access, model calls or remediation | Review live connector permissions separately |

### Task 04 verification

| Status | Scope | Evidence in tests/test_assessment.py |
| --- | --- | --- |
| Implemented | Three outcomes, cited findings and SQLite integrity | test_end_to_end, test_multiple_independent_impacts_and_roundtrip |
| Implemented | Freshness, severity, retries, conflict and missing observations | test_freshness_and_critical_duration, test_pipeline_retry_preserves_incident, test_conflict_and_recovery, test_absent_failed_partial_and_budget_limited_sources |
| Implemented | Isolation, content integrity and untrusted text | test_foreign_and_forged_reference_rejected, test_untrusted_text_and_log_concentration |
| Partial | Local numeric and structural indicators, bounded series only | test_past_only_zero_variance_and_short_baseline, test_schema_and_context_cannot_prove_impact |
| Deferred | Multi-resource reasoning, causal verification, orchestration and held-out evaluation | Future Tasks 05–08 |
| Unverified | Organizer scoring, real-world detection accuracy | No organizer benchmark supplied |

## Project plan and audit tracker

Level 1 priority is evidence-backed detection, investigation and diagnosis.
The owner supplied this sequence in Audit 02 section 3. Earlier documents
had no verified numbered future plan. See the public rules below.
Follow [architecture](architecture.md) and AGENTS.md. Discover native skills
at each handoff, inspect only relevant guidance and check global instructions.
Keep retrieval scoped and read-only. Retain evidence IDs and uncertainty.

| Stage | Responsibility | Status |
| --- | --- | --- |
| Task 01 | Foundation, architecture and contracts | Implemented |
| Task 02 | Gateway and evidence management | Implemented locally |
| Audit 01 | Review 01–02 | [12 repairs](audits/audit-01.md), 49 tests |
| Task 03 | Adapters and normalization | Implemented offline |
| Task 04 | Detection, false alarms, domains and severity | Partial, provisional policies |
| Audit 02 | Review 03–04 | [Conditional](audits/audit-02.md), 111 tests |
| Task 05 | [Competing hypotheses and investigation planning](investigation-planning.md) | Implemented offline |
| Task 06 | [Adaptive autonomous workflow](adaptive-investigation.md) | Implemented offline, Audit 03 pending |
| Audit 03 | Review 05–06 | Pending |
| Task 07 | [Diagnosis, timeline, dependencies and verification](diagnosis.md) | Offline, limited mechanisms |
| Task 08 | [Evaluation](evaluation.md), [security and reliability](security-reliability.md) | Tested offline, independent review pending |
| Audit 04 | Review 07–08 | Pending |
| Task 09 | UI and system integration | Locally verified in Chrome |
| Task 10 | Documentation, demonstration and submission | Local materials prepared, external submission pending |
| Audit 05 | Final comprehensive audit | Pending |

## Requirement ownership

R items come from the supplied Task 01 brief section 4. A items come from
the Audit 02 brief. Paths below are relative to app. Tests refer to
tests/test_NAME.py or tests/unit/test_NAME.py and passed in Audit 02.
Contract checks verify structure only.

| ID and requirement | Implementation | Verification | Status and remaining owner |
| --- | --- | --- | --- |
| R01 Signal intake | schemas/signal.py | contracts validation | Implemented for local POST and CLI intake |
| R02 Incident and false alarm | assessment/engine.py | assessment recovery, audit02_cases | Implemented offline, evaluate 08 |
| R03 Failure domains | assessment/models.py and engine.py | audit02 domains | Partial, validate mappings 08 |
| R04 Severity | assessment/engine.py | assessment freshness, audit02 outage | Partial, rubric review 08 |
| R05 Dynamic hypotheses | hypotheses/planner.py and workflow/reasoning_runtime.py | planner and runtime proposal/revision tests | Deterministic candidates plus provisional model proposals; blind cases pending |
| R06 Autonomous collection | workflow/discovery.py, controller.py and Gateway | discovery, integration and six paired scenario cases | Integrated local path; synthetic only |
| R07 Timeline | workflow/reconstruction.py and hypotheses/context.py | temporal context and paired controller tests | Timeline references influence simulated ranking; causality remains separate |
| R08 Dependencies | workflow/reconstruction.py, planner.py and hypotheses/context.py | cross-resource relation and selection test | Authorized edge influence checked; no live topology |
| R09 Root cause | workflow/diagnose.py | diagnosis local mechanism | Four bounded origin checks plus proximate scheduler failures |
| R10 Evidence-backed chains | workflow/diagnose.py | replay forgery and association tests | Local link verified offline |
| R11 Confidence and weak evidence | assessment/engine.py | assessment shared correlation | Partial, validate 08 |
| R12 Missing evidence | assessment/models.py and workflow/controller.py | test_stops and test_collection_outcomes | Offline stops implemented |
| R13 Audit traces | evidence/store.py and workflow/execution.py | test_rollback_and_recovery_after_gateway | Local call, step and plan links implemented |
| R14 Tool and model usage, seed and version | providers/base.py, config/settings.py, workflow/execution.py | provider tests, runtime reasoning tests, recovery regression | PASS for local controller records and bounded usage; external provider unverified |
| R15 Unseen incidents and no fixed answers | evaluation/benchmark.py | test_benchmark.py | Nine held-out synthetic cases, organizer cases unverified |
| R16 Read-only, no remediation | tools/policy.py | security denials | Implemented locally, human approval deferred beyond Level 1 |
| R17 No invented facts or unsupported causal claims | workflow/diagnose.py | replay and masked identifier tests | Replay and linked evidence checks on synthetic incidents |
| R18 Untrusted text and masking | security/redaction.py | test_privacy.py and test_resilience.py | Partial, offline patterns only |
| A01 Ten authorized sources | adapters/catalog.py | audit02 all categories | Implemented offline, reliability 08 |
| A02 Organizer scope and deliverables | Public listing below | No official tests | Partial, verify scoring and detailed rubric before Tasks 08 and 10 |

## Public rules verified during Task 06

The [IIT Madras event listing on Unstop](https://api.unstop.com/hackathons/shaastra-fedex-hackathon-2027-iit-madras-1866058)
was reviewed on 23 December 2026. This updates the historical Audit 02 gap.
The project roadmap is the owner's sequence. It is separate from organizer stages.

| Organizer expectation | Project evidence and gaps |
| --- | --- |
| Level 1 detection, classification, investigation and evidence-backed diagnosis | R01–R12. Offline timeline, bounded dependencies and a local scheduler mechanism implemented. Live-platform intake and broader causal coverage remain incomplete. |
| Read-only access and human approval | R16. The gateway exposes no change operation. Level 2 recommendations and approval packages are outside scope. |
| Open-ended failure classes and hidden cases | R15. Domain and metric rules are provisional. Unmapped incidents can stop with insufficient support. No hidden benchmark ran. |
| Retrieved content is untrusted and sensitive values require masking | R18. Only typed requests can run. Regex masking has limits. |
| Cite actual observations and disclose uncertainty | R11–R13, R17. Diagnosis and replay preserve citations, alternatives and gaps. |
| Reproducibility and usage reporting | Controller records provider/model, attempts, mode, usage measurement and concise action rationale. Prompt and chain-of-thought are not persisted. External provider execution remains unverified. |
| Submission | Level 1 lists repository and presentation links. Confirm stage-specific design, demonstration and reporting requirements in Task 10. |

## Intelligence upgrade checkpoint

| Requirement | Implementation | Verification | Status |
| --- | --- | --- | --- |
| First reads from one signal and authorized catalog | `app/workflow/discovery.py`, `app/demo_autonomous.py` | Adaptive initial source selection and paired evidence tests | PARTIAL: deterministic fallback, synthetic sources |
| OpenAI-compatible structured provider | `app/providers/openai_compatible.py`, `app/workflow/controller.py` | provider transport and controller integration tests | PASS for mock/injected path; real credentials and provider support remain unverified |
| Adaptive model-backed action selection | `app/hypotheses/context.py`, `app/workflow/reasoning_runtime.py`, controller | six paired synthetic cases and Gateway execution assertions | PASS for bounded synthetic paths; no genuine model score |
| Timeline/dependency context | `app/hypotheses/context.py` | resource-specific evidence-reference test | PASS for observed evidence exposure; not causal verification |
| Generalized causal verification | `app/workflow/diagnose.py` | diagnosis tests | PARTIAL: four bounded origin checks and scheduler propagation |
| Expanded independent evaluation | `evaluation/v1` | benchmark tests | PARTIAL: 24 original plus 18 expanded visible cases, blind evaluation pending |
| Live read-only service demonstration | `app/demo_live_service.py` | local HTTP end-to-end test and demo | PARTIAL: active loopback synthetic pipeline service; no GCP connector |
| Audits 03 and 04 | `docs/audits/audit-03.md`, `docs/audits/audit-04.md` | Findings reproduced locally | PASS: internal audit, not external review |

## Official Level 1 requirement check

Based on the [IIT Madras listing on Unstop](https://unstop.com/hackathons/shaastra-fedex-hackathon-2027-iit-madras-1866058),
checked 24 December 2026. Level 1 is Observe, Detect and Diagnose; the listing calls for a working
read-only reusable agent, evidence-backed root cause and confidence, hidden
incident generalization, masked sensitive data, uncertainty reporting, and a
live demonstration. The public deliverable list also includes setup/docs,
reasoning traces, and model/usage declarations.

| Official requirement | Component | Verification | Status |
| --- | --- | --- | --- |
| Observe a signal and detect incident versus false alarm | signal schema and assessment | assessment suite and offline benchmark | PARTIAL: synthetic policy fixtures only |
| Classify failure domain and severity | `app/assessment` | assessment suite, benchmark | PARTIAL: deterministic thresholds, see current evaluation results |
| Investigate from one signal | `app/workflow/discovery.py`, Gateway/controller | autonomous demo, paired source-selection tests and benchmark | PARTIAL: local synthetic sources; external catalog behavior unverified |
| Reconstruct timeline and trace dependencies | `app/workflow/reconstruction.py` | diagnosis suite | PARTIAL: offline, dependency topology is not causation |
| Diagnose causal root with confidence and supporting evidence | `app/workflow/diagnose.py` | replay verification and demo | PARTIAL: four scoped root mechanisms plus proximate links |
| Stay read-only against investigated systems | tool policy and Gateway | security/controller tests; loopback GET demo | PASS for registered local capabilities; no GCP connector |
| Reusable across unseen incidents; no known-answer hardcoding | planner, benchmark | visible synthetic split | PARTIAL: no genuinely blind/organizer run; narrow causal verifier |
| Treat retrieved text as data and mask sensitive values | redaction/provider boundary | privacy and provider contract tests plus injected-provider context test | PARTIAL: tested patterns through the real controller; no genuine live model path or general DLP |
| Report weak evidence and missing observations | assessment and report | inconclusive/diagnosis suite | PASS for covered local scenarios |
| Provide live demo | `app.demo_live_service` | active loopback synthetic service test | PARTIAL: local service only, not live GCP/data platform |
| Document model/prompt/seed/config and tool usage | provider/report structures and `docs/runtime-ai.md` | config, provider transport and controller usage tests | PARTIAL: runtime model path is integrated and simulated; genuine provider compatibility is unverified, raw prompt is intentionally not persisted |
| Provide one-command setup and design/reasoning artifacts | README and docs | commands/docs inspection | PASS locally with Windows launcher, four-page design and five report/trace pairs |

The public page lists failure classes without limiting incidents to them.
It supplies no numeric severity thresholds or hidden scoring benchmark.

The owner deferred independent Audit 03 until after Tasks 07 and 08.
The tracker preserves the original ten tasks and five audits. The new
engineering checks do not constitute an independent audit.

## Block A.1 corrective verification (24 December 2026)

| Gate | Evidence added | Result and remaining limit |
| --- | --- | --- |
| A12 unsupported evidence rejection | `tests/test_block_a1.py`; controller response revalidation and citation checks in `workflow/reasoning_runtime.py` | PASS for nonexistent, foreign, unretrieved, malformed, mixed, failed-call, revision and rationale references. Rejection is recorded and configured fallback remains bounded. ID membership is not semantic relevance. |
| A16 contradiction-aware revision | Controller integration scenarios in `tests/test_block_a1.py`; `ReasoningRecord.revisions` | PASS for compatible schema/authorization alternative and late deployment timing. Contextual observation references are traceable without claiming causal support. Broader independent causal verification remains partial. |
| A17 unavailable evidence replanning | Controller/Gateway scenarios in `tests/test_block_a1.py`; failure event reconstruction in `workflow/reconstruction.py` | PASS for unavailable, empty, timeout, temporary failure, optional source, upstream resource, and no-alternative termination. All reads remain bounded and authorized. Live service failure modes remain unverified. |
| A25/A26/A27 adaptive diversity and integration | Six matched behavior pairs and multi-step follow-ups in `tests/test_block_a1.py` | PASS for these deterministic synthetic paths. Tests demonstrate controller behavior, not model accuracy, broad generalization, or an expanded benchmark score. |
| A37 provider integration | Mock HTTP request through `investigate()` and offline no-call assertion in `tests/test_block_a1.py` | PASS for local transport/schema request/controller integration and offline isolation. Genuine external model execution remains pending. |

The new targeted suite has 29 passing cases. It does not revise any saved
benchmark results. The test-only context-rule provider is explicitly synthetic;
no paid or external request was made. See [Block A.1 evaluation notes](evaluation.md#block-a1-controller-verification)
and [runtime verification](runtime-ai.md#verification-evidence) for metric
limits and scenario details.

## Block B and C verification

| Requirements | Local implementation and checks | Remaining scope |
| --- | --- | --- |
| R01?R08 | `investigate_incident` composes the existing Gateway, planner, provider and controller. CLI, loopback, budget and API tests exercise it. | Synchronous local catalogs, bounded deterministic fallback |
| R09?R12, R17 | Diagnosis and replay check origin, proximate links, counterevidence and missing stages. See [diagnosis](diagnosis.md). | Explicit patterns, heuristic confidence |
| R13?R14, R16, R18 | SQLite v4 persists terminal reports. Typed GET views expose bounded evidence previews, timing, steps and model usage. API tests cover restart, rejected scope and validation privacy. | Local trusted store, no tenant authentication |
| R15 | [Separate benchmark results](evaluation.md) cover visible v1 and expanded cases, including negative controls. | No blind or genuine model score |

## Tasks 09 and 10

| Requirement | Implementation | Verification |
| --- | --- | --- |
| Single-signal interactive review | `app/api/routes.py`, `frontend/src/` and local SQLite history | `tests/unit/test_console.py` and `frontend/tests/examine.mjs` |
| Evidence, decision replay and causal review | Evidence drawer, graph, timeline, hypotheses, trace and exports | Six [sample reports](submission/sample-reports/) and matching [traces](submission/investigation-traces/) |
| Reproducible demonstration | `scripts/start.ps1`, [guide](submission/demo-guide.md), [design](submission/design-document.pdf) | [Product examination](submission/submission-checklist.md) |
| Model, prompt, seed and usage reporting | [Usage declaration](usage-declaration.md) | Offline samples and separate simulated check. No live provider claim. |

## Phase 4 and Phase 5 finalization

| Requirement | Implementation | Verification | Status and boundary |
| --- | --- | --- | --- |
| Upload real-world evidence exports | `app/ingestion.py`, `/investigations/upload`, custom investigation UI | Ingestion API/unit tests; browser upload journey | PASS for bounded JSON, JSONL, CSV and plain-text files. Intake is operator-provided evidence, not direct source-system access. |
| Preview, map and report provenance | Upload preview, safe filename and record reference metadata, evidence view | Upload preview and persisted evidence tests | PASS for implemented mappings, masking, accepted/rejected counts and per-investigation isolation. Unsupported shapes are rejected or require mapping. |
| Live incident source | `app/live_source.py`, `/live/*`, live investigation UI | Configured and missing-file unit cases; synthetic producer | PARTIAL: administrator-configured local file only; no cloud, OpenTelemetry or production streaming connector. |
| Live alert intake and duplicate handling | Structured signal schema, live API and bounded backend duplicate cache | API tests, configured synthetic file and end-to-end live browser journey | PARTIAL: common error-word heuristic and five-minute in-process dedupe; no sustained production alert engine. |
| Discovered resources, source coverage and impact review | Per-request registry, tool records, report evidence, dependency graph and missing-evidence view | Upload journey, live journey and report/graph browser checks | PARTIAL: uploaded/live scope is isolated and visualized; the system does not provide a fleet-wide source inventory or authenticated cloud discovery. |
| Workflow and recorded replay | Existing recorded controller events plus UI replay controls | Browser tests exercise step, speed, play/pause and report navigation | PASS for replay of completed recorded events; it is not live execution progress. |
| New unfamiliar-case evaluation | `evaluation/phase4/`, `evaluation/phase4_benchmark.py` | 17-case deterministic offline run; labels read after execution | PARTIAL: 11/17 detection, 13/17 domains, 9/13 top hypothesis, 0/2 root causes. This visible synthetic set is not organizer-hidden or independently blind. |
| Genuine AI reasoning on live platform evidence | Existing optional provider abstraction; current runtime status | `/runtime` reports unconfigured; all sample and evaluation traces show 0 genuine model calls | UNVERIFIED: no eligible provider was configured or tested, and local synthetic rules are not genuine AI participation. |
| Reasoning traces and exports | Stored trace API plus JSON, Markdown and print views | Six fresh sample pairs; browser export equality and timeline/replay checks | PARTIAL: runtime generates per-run traces, while saved submission samples cover six synthetic cases rather than every evaluation case. |
| Launch and user-facing docs | `scripts/start.sh`, `scripts/start.ps1`, README, demo script and design source | Windows launcher; frontend build/lint; POSIX shell syntax; four-page PDF regenerated | PASS for documented local launch and evidence workflow. |
| Submission artifacts and usage declaration | Sanitized browser-captured report/trace files and `docs/usage-declaration.md` | Fresh disposable database; six reports/traces; upload and live journeys passed; zero external model calls | PASS for local reproducibility artifacts. These are synthetic data and do not establish blind competition performance. |

The phase 4 benchmark uses no model: adaptive steps and model calls are both
zero. The new cases are visible developer-authored fixtures, so they measure
regression on unfamiliar evidence arrangements but do not establish blind
generalization. The local live-file path and the uploaded-file path are
read-only from the investigated-system perspective; only the separate
synthetic producer writes its explicitly named demo file.

External evaluation, presentation delivery and publication remain outstanding.

## Level 2 recommendation and human review

| Requirement | Implementation | Verification and boundary |
| --- | --- | --- |
| Evidence-backed recommendation eligibility and abstention | `app/remediation/planner.py` and `app/remediation/safety.py` | Planner and safety tests cover schema, configuration, permission, false alarm, incomplete evidence, recovery and fabricated citations. Corrective proposals require a verified originating cause. |
| Risk, impact, validation, rollback and safety gate | Typed Level 2 contracts and dependency-aware safety assessment | Targeted tests cover unknown prior state, potential downstream exposure, contradictory evidence, sensitive text and mandatory planning. No execution operations exist. |
| Versioned approval, human decisions and replay events | `app/remediation/approval.py`, `app/evidence/store.py`, `/approval-packages/*` | Approval tests cover persistence, migration, exports, feedback, revision, stale/duplicate decisions and report immutability. Human events are persisted and replayed. |
| Integrated review UI and exports | Investigation tab in `frontend/src/level2.tsx` | Level 2 Playwright journey covers recommendation, review, approval, revision, exports and replay. Runtime remains local and provider-mock. |

See the [Level 2 workflow guide](level2-implementation.md) for demonstration
steps and remaining scope.

## Consolidated product-upgrade checkpoint

| Area | Implemented evidence | Current boundary |
| --- | --- | --- |
| Evidence-specific Level 2 proposals | Planner now ties each proposal and target to the verified cause; planner and safety tests cover schema, permission, configuration, deployment, incomplete evidence and unsupported references. | Unknown technical values remain explicit; no write operations exist. |
| Approval and exports | A shared backend readiness predicate gates status and decisions. Human packages expose readable verified claims and evidence labels while JSON retains claim IDs; missing-information entries are deduplicated. | A real person must record any decision; this checkpoint leaves the demonstration package pending. |
| Replay and hypothesis lifecycle | Recorded tool, reasoning and typed hypothesis evaluation events are grouped into workflow phases and retain their recorded order and evidence references. The final competition run persisted 24 hypothesis events. | Unrecorded stages are not presented as executed. |
| Controlled operational demonstration | Disposable processor produced a baseline, schema revisions and actual SQL failure. NEXUS retrieved four evidence records with two read calls, verified the removed-column cause, and produced a safety-ready package pending human review. | Local synthetic producer and file catalog only; no production/cloud integration. |
| Unfamiliar incidents | Independent 16-case Level 1 set, isolated observations and unchanged answer key, evaluated through `investigate_incident` with temporary stores. Final run: detection 14/16, exact domains 15/16, severity 14/16, top hypothesis 11/12, roots 2/2, verified links 9/11, cited references 32/32 valid, bounded 16/16. Five cases produced eight adaptive follow-up steps, seven with retrieved evidence; 24 hypothesis lifecycle events; zero model calls. | Visible synthetic cases; no Level 2 gate metric or organizer-held evaluation. The two false-alarm labels lack a preceding incident/alert record. |
| Genuine AI participation | Offline run recorded zero model calls and zero tokens. | No external model requests were made; genuine provider compatibility remains unverified. |

These results are not a claim of competition readiness. Final consolidated
backend, frontend, browser and export checks are recorded only after the
current implementation checkpoint is integrated.
