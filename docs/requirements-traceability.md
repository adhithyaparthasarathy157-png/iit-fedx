# Requirements traceability

| Hackathon requirement | Planned component | Status through Task 02 | Test coverage |
| --- | --- | --- | --- |
| Abnormal signal ingestion | `AbnormalSignal` | Implemented | valid, invalid, timezone tests |
| Incident and severity status | enums/state/report | Implemented as contracts | report/state serialization |
| Failure-domain classification | `FailureDomain` | Implemented as contract | hypothesis usage |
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
| Retrieval/connectors | registry, gateway, SQLite | Local fixtures implemented, live adapters pending | test_offline_demo |
| Incident detection engine | LangGraph workflow nodes | Planned | Not applicable yet |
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
