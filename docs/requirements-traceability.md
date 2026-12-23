# Requirements traceability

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
had no verified numbered future plan. Organizer requirements remain missing.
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
| Task 06 | Adaptive autonomous workflow | Pending |
| Audit 03 | Review 05–06 | Pending |
| Task 07 | Diagnosis, timeline, dependencies and verification | Pending |
| Task 08 | Evaluation, security and reliability | Pending |
| Audit 04 | Review 07–08 | Pending |
| Task 09 | UI and system integration | Pending |
| Task 10 | Documentation, demonstration and submission | Pending |
| Audit 05 | Final comprehensive audit | Pending |

## Requirement ownership

R items come from the supplied Task 01 brief section 4. A items come from
the Audit 02 brief. Paths below are relative to app. Tests refer to
tests/test_NAME.py or tests/unit/test_NAME.py and passed in Audit 02.
Contract checks verify structure only.

| ID and requirement | Implementation | Verification | Status and remaining owner |
| --- | --- | --- | --- |
| R01 Signal intake | schemas/signal.py | contracts validation | Partial, API 09 |
| R02 Incident and false alarm | assessment/engine.py | assessment recovery, audit02_cases | Implemented offline, evaluate 08 |
| R03 Failure domains | assessment/models.py and engine.py | audit02 domains | Partial, validate mappings 08 |
| R04 Severity | assessment/engine.py | assessment freshness, audit02 outage | Partial, rubric review 08 |
| R05 Dynamic hypotheses | hypotheses/planner.py | test_planning.py alternatives and conflicts | Implemented offline, evaluate 08 |
| R06 Autonomous collection | tools/gateway.py and hypotheses/planner.py | planning limits and scope | Partial, execution 06 |
| R07 Timeline | timeline/models.py | contracts report | Partial, reconstruction 07 |
| R08 Dependencies | adapters/catalog.py | adapters cycles | Partial, trace 07 |
| R09 Root cause | workflow/diagnosis.py | contracts verification | Partial, engine 07 |
| R10 Evidence-backed chains | workflow/diagnosis.py | contracts claim links | Partial, independent verification 07 |
| R11 Confidence and weak evidence | assessment/engine.py | assessment shared correlation | Partial, validate 08 |
| R12 Missing evidence | assessment/models.py and hypotheses/plan.py | planning stops | Implemented locally, adaptive follow-up 06 |
| R13 Audit traces | evidence/store.py | pipeline occurrences | Partial, workflow tracing 06 |
| R14 Tool and model usage, seed and version | tools/records.py and providers/base.py | pipeline, provider | Partial, enforce model budget and record prompts safely 06 |
| R15 Unseen incidents and no fixed answers | assessment/engine.py | audit02 transformations | Unverified, benchmark 08 |
| R16 Read-only, no remediation | tools/policy.py | security denials | Implemented locally, human approval deferred beyond Level 1 |
| R17 No invented facts or unsupported causal claims | evidence/models.py and workflow/diagnosis.py | pipeline and contracts | Partial, causal verification 07 |
| R18 Untrusted text and masking | security/redaction.py | security and audit02 masking | Partial, live-model defenses 08 |
| A01 Ten authorized sources | adapters/catalog.py | audit02 all categories | Implemented offline, reliability 08 |
| A02 Official Level 1 and 2, domains, severity, scoring and submission | No organizer source | No official tests | Blocked, obtain before scoring 08 and submission 10 |
