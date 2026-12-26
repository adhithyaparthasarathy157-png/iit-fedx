# NEXUS engineering verification - 26 December 2026

This record describes local working-tree checks, not organizer scoring or production certification. The continuation results below supersede earlier blocked/partial statements in this file and in older submission notes.

## Live controlled demonstration

Command exercised:

```powershell
.venv\Scripts\python.exe scripts\start_controlled_demo.py --port 8021 --workdir output\portable-demo-final
```

The launcher ran a separate shipment processor through a healthy baseline, schema revision and actual SQLite query failure. It served NEXUS on loopback and returned `{"status":"ok","version":"0.1.0"}` from `/health`. NEXUS ingested the abnormal signal, investigated the generated catalog read-only, and reported the supported `landing.shipments.zone` removal diagnosis with four evidence records. It generated a recommendation, medium risk, two impact statements, two before-change and three after-change checks, two rollback prerequisites, and a version 1 package left at `pending_review` with no decision history.

Operational database SHA-256 before/after: `851c98f44a51c94751ed1d2d87d7ac59f1bdce18cb35bacf6ef4c5278dc56de3` (unchanged). NEXUS did not modify the operational database. This is synthetic local telemetry and a local read-only catalog, not a production source.

## Verification results

| Area | Result | Evidence |
| --- | --- | --- |
| Focused backend regressions | PASS: 86 passed | `tests/test_diagnosis.py`, `tests/test_controller.py`, `tests/test_runtime_reasoning.py` |
| Earlier complete backend suite | PASS: 342 passed | Complete suite ran in the preceding engineering pass. It was not repeated for these frontend-only continuation edits. |
| Ruff | PASS | `ruff check app tests examples evaluation`; `ruff format --check app tests examples evaluation` |
| Frontend typecheck and build | PASS | Direct Node 24 TypeScript check and Vite production build. Existing dependency `use client` notices remain. |
| Browser review flow | PASS | Level 2 approval, revision, export and replay journey passed on current local server. Approval tests use separate demo investigations. |
| Screenshot/browser capture | PASS | Dashboard, new investigation, overview, workflow replay, evidence and detail, timeline, dependencies, hypotheses, activity and approval document. Overview viewport checks: 1920x1080, 1440x900, 1366x768, 1280x720, 768x1024 and 390x844; no horizontal overflow. |
| Adversarial evaluation | PASS on 25 visible synthetic cases | Detection 25/25; exact domains 25/25; severity 25/25; top hypothesis 22/22; root cause 4/4; verified causal links 5/5; citations 61/61; bounded runs 25/25; unsupported roots 0; model calls 0. Full per-case output is `evaluation/adversarial20/results.json`. |
| Presentation source | PASS | Editable 12-slide source includes slide content, visual directions and speaker notes. No PPTX was rendered. |

The dependency graph for the controlled processor has no reported dependency edge and the live capture shows the empty state. The topology screenshot uses the separate built-in schema fixture; it is not evidence that the controlled workload has a dependency edge.

## Reasoning, AI and limits

The overview shows requested execution mode separately from recorded reasoning events. For the launcher run, the result came from rules-based deterministic reasoning: zero model requests, zero accepted model responses and zero model calls. No credentials were read and no external request was initiated. Genuine external AI participation is unverified.

The adversarial set has unfamiliar resource names and covers dataset ambiguity/mismatch, conflicting and missing evidence, unrelated changes, upstream failures, false alarms, access-policy evidence, hostile retrieved text, duplicates and multiple candidate causes. Its expected labels are visible and locally authored; the runner completes each investigation before scoring against its answer file. It is not an organizer-held blind set or independent external assessment.

Production connectors, Docker execution, complete accessibility review, blind evaluation and external model compatibility remain unverified. Do not claim competition readiness while those mandatory or organizer-specific requirements remain open.

## Current submission artifacts

- Portable launcher: `scripts/start_controlled_demo.py`
- Three-minute demo guide: `docs/submission/live-demo-three-minute.md`
- Requirements addendum: `docs/requirements-traceability.md`
- Editable presentation source: `docs/submission/presentation-source.md`
- Screenshots: `docs/submission/screenshots/` and `output/playwright/`
- Independent evaluation: `evaluation/adversarial20/`
- Latest controlled run and persisted summary: `output/portable-demo-delivery/`

Git status was reviewed. Existing user changes remain in the worktree. No commit, push, reset, credential access or external publication was made.
