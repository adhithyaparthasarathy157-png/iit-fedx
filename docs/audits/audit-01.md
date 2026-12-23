# Audit 01 — Tasks 01 and 02

23 December 2026 · Level 1 · local fixtures only

## Reproduction

The verified nested repository started with 55 untracked project files and
no commits. The original 49-entry .git/task01.tar remains intact.
.git/pre-audit01.tar contains the 55-file pre-repair snapshot. Both are
local recovery aids outside the commit. No real database was opened.

| Check | Before | After |
| --- | --- | --- |
| Offline uv lock check and locked sync | Pass | Pass, same 60 lock entries |
| Ruff | Pass | Pass |
| pytest | 32 passed | 49 passed, zero skipped |
| TestClient and Uvicorn loopback | 200 | 200, status ok and version 0.1.0 |
| Temporary demo | 4 calls, 3 facts, 3 references, 2 log occurrences | Identical counts and masked token |
| Compose config | Pass | Pass |

Windows, CPython 3.11.16, SQLite 3.53.1 and uv 0.12.8. Offline sync used
the local cache. uv pip check found 56 compatible installed packages.
Registry entries use PyPI. Pydantic became a direct dependency without version
changes. NetworkX remains reserved for future dependency analysis. Neither
a clean online install nor Python 3.12 was tested. No vulnerability scanner
or advisory lookup ran. Docker Desktop's Linux engine pipe was unavailable,
so image build and container health remain unverified.

## Confirmed findings

The initial expanded suite produced 11 failures and 34 passes before fixes.
The subsequent saturation probe also failed on the original dispatcher.
Tests below use synthetic data. Paths and lines refer to the repaired source.
All 12 findings were repaired. Counts are 0 critical, 3 high, 6 medium,
3 low and 0 informational.

| ID | Severity | File and line | Expected, observed and cause | Repair | Regression or check |
| --- | --- | --- | --- | --- | --- |
| A01 | MEDIUM | app/evidence/store.py:45–83 | Renamed payload column passed startup because only version and table names were checked | Compare application schema with a fresh v1 database and reject drift without recreation | test_incompatible_schema_preserved |
| A02 | HIGH | app/evidence/store.py:51,131,149,186,208 | Foreign investigation payload was returned and missing occurrence links went unnoticed because JSON and relational identities were independent | Check fact identity, digest and origin during reads and reuse, compare returned audit IDs and links | test_store_checks_identity_and_reuse, test_history_checks_occurrences |
| A03 | HIGH | app/workflow/state.py:41,90 and app/workflow/report.py:37 | Foreign calls, dangling links and inconsistent usage passed field-only validation | Cross-check declared nodes, references, ownership and bounded usage | test_state_cross_checks, test_incident_report_serializes_evidence_timeline_and_dependencies |
| A04 | HIGH | app/workflow/diagnosis.py:24,46 | A verified diagnosis accepted an unsupported unverified claim because only claim presence was required | Validate claim verification, unique identities and conflicting support | test_verified_diagnosis_requires_verified_links |
| A05 | MEDIUM | app/tools/records.py:46 | A reversed microsecond interval rounded to zero and failed calls could carry evidence | Compare timestamps directly and restrict evidence-bearing statuses | test_audit_record_consistency |
| A06 | MEDIUM | app/security/redaction.py:22, app/schemas/signal.py:31, app/workflow/state.py:86 | Digest header suffix, email metric names and error strings escaped partial filtering | Mask header lines and apply text filtering at intake | test_secondary_redaction |
| A07 | MEDIUM | app/config/settings.py:19 | Invalid environment value appeared in formatted validation errors under default settings | Hide inputs and trim settings strings | test_invalid_environment_is_private |
| A08 | MEDIUM | app/providers/fake.py:40 | Raw model validation error exposed the fixture response outside the provider | Translate validation failures to a fixed provider error | test_invalid_provider_payload_is_private |
| A09 | LOW | app/tools/fixtures.py:10 | Nested metadata changed after registration because tuples retained mutable members | Deep copy registered observations | test_registered_rows_are_snapshots |
| A10 | MEDIUM | app/tools/gateway.py:20,154 | Ninth read waited for a deadline with eight occupied workers because the executor limited threads only | Reserve one slot through completion and audit saturation | test_saturated_readers_reject_new_work |
| A11 | LOW | .gitignore:18 and .dockerignore:13 | Sample archives and key bundles lacked exclusions | Extend repository and build exclusions | git check-ignore and context inspection |
| A12 | LOW | pyproject.toml:11 and uv.lock:279,297 | Direct Pydantic imports relied on transitive installation | Declare existing dependency explicitly | Lock comparison, offline sync and pip check |

## Qualitative coverage and limits

Coverage tooling was unavailable. The matrix describes exercised paths.

| Area | Verified | Remaining boundary |
| --- | --- | --- |
| Contracts | UTC, invalid enums, nonfinite numbers, extra fields, JSON restoration, two sequential LangGraph nodes preserving history and updating hypotheses | Mutable state requires explicit revalidation and list merging. Model validation cannot establish causal truth or database ownership of arbitrary UUIDs |
| Gateway | Registration snapshot, exact aliases, operation and parameter checks, empty, invalid, partial and oversized batches, exact byte cap, failures and denials | Trusted Python readers require review. The agent interface offers no generic execution, SQL, filesystem or arbitrary network tool |
| Concurrency | Eight requests compete for two attempts, repeated request IDs charge separate attempts, elapsed limit, late completion, saturation and duplicate owner rejection | Running readers can delay shutdown. Validation and commits can outlast the wait limit. No restart recovery, ingress throttling or distributed budgeting |
| SQLite | Foreign keys, integrity check, transaction rollback, total failure and recovery, schema rejection, reopening, shared-file writers, time ranges, unknown times, paging and occurrence history | Local trusted file only. Chronology and provenance indexes support scoped lookups. No migrations, stable snapshots across page requests or crash-injection tests |
| Evidence | Immutable nested metadata, distinct resource and event IDs, duplicate reuse, content change rejection, masked demo | Digest covers sanitized content only. No authenticated provenance or complete corruption scan |
| Privacy and provider | Synthetic credentials, PII, inert instructions, error suppression, audit outage log, fake output, seed and zero usage | Regex masking has gaps. Use non-sensitive identifiers and reviewed narrative fields. No live provider, native model timeout or prompt-injection resilience benchmark |

The foundation supports further local work with one gateway per fresh
investigation. Only log, metric and schema fixtures run. Detection, diagnosis,
live connectors, autonomous investigation and held-out incident evaluation
remain pending. Level 1 is incomplete. No Task 03 work or remediation was added.
