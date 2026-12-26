# Local examination and submission checklist

## Continuation results (supersede older figures below)

The final continuation captured current browser screenshots and refreshed the
evidence set. The older counts and the eight-slide reference in the initial
record below describe an earlier run.

| Gate | Latest result | Evidence |
| --- | --- | --- |
| Portable live demo | **Pass, local synthetic workload** | `scripts/start_controlled_demo.py` launched NEXUS, passed `/health`, ran an independent processor through baseline/schema change/query failure, investigated read-only, prepared a pending-review package, and confirmed the operational SQLite SHA-256 was unchanged. Latest run artifacts and persisted summary: `output/portable-demo-delivery/`. |
| Focused backend regressions | **86 passed** | `tests/test_diagnosis.py`, `tests/test_controller.py`, `tests/test_runtime_reasoning.py` |
| Independent unfamiliar-resource evaluation | **25 cases** | Detection 25/25; domain 25/25; severity 25/25; top hypothesis 22/22; root cause 4/4; causal links 5/5; citations 61/61; bounded 25/25; unsupported roots 0. Visible synthetic set, not blind. |
| Frontend and browser | **Pass** | TypeScript check and Vite build passed; current Level 2 approval/revision/export/replay journey passed; screenshot capture passed at six viewports. Existing dependency `use client` build notices remain. |
| Reasoning transparency | **Pass for tested deterministic run** | Requested mode and actual events are separately shown. The demo had zero model calls. No credentials or external model requests were used; genuine provider participation remains unverified. |
| Presentation | **Complete editable source** | [12-slide source](presentation-source.md) includes slide text, visual guidance and speaker notes. No rendered PPTX was generated. |

Current screenshots are in [`screenshots/`](screenshots/) and
[`output/playwright/`](../../output/playwright/). They cover the dashboard,
new investigation, overview, evidence and detail, timeline, graph, hypotheses,
investigation activity, grouped replay, approval document, and phone layout.
The live controlled investigation has no dependency edge; the graph image uses
the separate built-in schema fixture to show the supported topology view.

See the [verification record](verification-2026-12-26.md),
[requirement traceability addendum](../requirements-traceability.md#continuation-verification-addendum--26-december-2026),
and [three-minute demo procedure](live-demo-three-minute.md) for details.

## Consolidated product-upgrade verification — 26 December 2026

The Level 1 and Level 2 implementation was checked on a fresh isolated local
SQLite database. The controlled processor run and the browser test records
were kept under the ignored `output/` workspace. Its pending approval package
was not approved, rejected or revised during final screenshot capture.

| Gate | Result | Scope and limits |
| --- | --- | --- |
| Backend suite | **336 passed** | `.venv\Scripts\python.exe -m pytest -q`; includes API, review, diagnosis, safety, hypothesis-event persistence and controlled-producer integration. |
| Ruff | **Pass** | `ruff check app tests examples evaluation`; `ruff format --check app tests examples evaluation`. |
| Frontend | **Pass** | `npm run typecheck`, `npm run build`, `npm test`, `npm run test:level2`, and `npm run test:live` passed. Vite emitted existing `use client` directive warnings for React Router and React Flow. |
| Browser layout | **Pass at checked widths** | 360, 390, 414, 1024, 1280, 1366, 1440 and 1920 CSS pixels; final 390px replay page width equalled viewport width. |
| Controlled operational demo | **Pass, local synthetic source** | Two read calls; four evidence references; verified removed-column cause; zero model calls/tokens. The separate producer database was left in the observed failed state. |
| Level 2 review safety | **Pass for covered paths** | Readiness-gated approval, immutable reviewed report, stale/duplicate checks, decision/replay, version/export checks, and revision request without a fabricated version. Tests used isolated storage; no final demo decision was recorded. |
| JSON, Markdown and print | **Pass** | JSON retains claim identifiers; human-readable package uses causal descriptions and evidence labels. Browser journey checked JSON/Markdown download and print invocation. |
| Design PDF | **Regenerated, 4 pages** | Editable design source has four fixed A4 sections; generated PDF contains four page objects. |
| Independent unfamiliar set | **Partial, visible synthetic cases** | 16 cases: detection 14/16, exact domains 15/16, severity 14/16, top hypothesis 11/12, roots 2/2, causal links 9/11, cited refs 32/32, bounded 16/16. Five cases produced eight follow-up steps; seven steps returned evidence; 24 hypothesis events persisted. Zero model calls. Not an organizer-held blind test. |
| Genuine AI | **Unverified** | No external model request or credential access. Controlled and evaluation runs recorded zero model calls. |

Final screenshots are in [`output/playwright/`](../../output/playwright/):
`final-dashboard.png`, `final-investigation-overview.png`,
`final-remediation.png`, `final-risk-impact.png`,
`final-validation-rollback.png`, `final-approval-package.png`,
`final-workflow-replay.png` and `final-workflow-mobile.png`.
The live lifecycle replay check is [`final-workflow-lifecycle.png`](../../output/playwright/final-workflow-lifecycle.png).
An editable slide deck was not generated because the workspace has no installed
slide-authoring or rendering tool; the [eight-slide outline](../presentation-outline.md)
contains the verified presentation content.

This verification does not establish organizer benchmark performance, external
AI participation or production cloud integration. Docker remains unverified.

Examined in headless Chrome 159.0.8154.113 on Windows using Python 3.11.16, Node 24.14 and npm 11.9. The browser drove the local FastAPI application. Only the health-outage response was deliberately substituted. The unknown investigation produced a real HTTP 404.

## Product journeys

| Journey | Expected | Observed after repairs | Result |
| --- | --- | --- | --- |
| Dashboard and launch | Reflect local history, offer synthetic scenarios | Empty state first, then four confirmed, one false alarm and one inconclusive. Refresh, sidebar and report links worked. | PASS |
| Schema | Establish origin only from matched evidence | Error plus two schema revisions, two verified chain entries and working citations. Browser JSON equaled persisted data; Markdown and print views omitted the internal investigation UUID. | PASS |
| Upstream | Separate cause from possible impact | Blocked task with unresolved initiator. Three resources and two directed edges. Node selection, zoom and fit worked. | PASS |
| Permission | Show the denial and protect sensitive fields | Authorization failure without an asserted origin. Drawer showed masking. Sentinel absent from evidence, trace and exports. | PASS |
| False alarm | Counter alert with healthy evidence | Separate false-alarm presentation and no root cause. | PASS |
| Sparse telemetry | Make uncertainty visible | Inconclusive with missing evidence, one read and zero facts. | PASS |
| Custom investigation and upload | Validate signals and isolated uploaded evidence | Missing message produced feedback. A custom signal reached the catalog. A CSV file previewed as one accepted record and its evidence appeared in the uploaded investigation. Simulation ran separately. | PASS |
| Live monitored signal | Connect only to the configured local source | Separate synthetic JSONL producer, opt-in monitoring and browser journey completed; one live-file evidence record was retrieved. | PASS (local synthetic source only) |
| History and inspection | Keep investigation identity across navigation | Search, filters, order, pagination on repeated runs, refresh, back and forward worked. Checked evidence filters, copy, Escape, timeline, hypotheses, trace and empty graph. | PASS |
| Errors and console | Avoid false success and recover | 404 and injected 503 produced expected browser diagnostics. Retry restored Connected. No unexpected console or request errors. | PASS |
| Responsive use | Retain navigation and controls | No page overflow at 1440×900, 1366×768, 1280×720, 768×1024 or 390×844. Mobile drawer fit 390×844. Keyboard skip link moved focus to content. | PASS |

The installed font package lacked the requested subset entry. The build now imports its local index. Graph SVG sizing is isolated from icon styles. Citation rows now separate timestamps from IDs. Confidence uses its own color. Mobile refresh styling is scoped to the dashboard. The browser test waits for the custom form before submitting. The first PDF layout overlapped its footers. Revised spacing leaves clearance on all four pages.

## Artifacts and checks

- [x] [Windows startup and CLI instructions](../../README.md), [demo guide](demo-guide.md) and [requirements](../requirements-traceability.md).
- [x] [Editable design](design-document.html) and [four-page PDF](design-document.pdf). Regenerate with `npm run render:design` from `frontend/`.
- [x] [Usage declaration with six report and trace pairs](../usage-declaration.md). Browser capture used an empty temporary database; report/trace records and cited fact membership were reviewed.
- [x] [Empty](screenshots/empty-dashboard.png) and [populated](screenshots/dashboard.png) dashboards, [new investigation](screenshots/new-investigation.png), [overview](screenshots/overview.png), [causal chain](screenshots/causal-chain.png), [evidence](screenshots/evidence.png), [drawer](screenshots/evidence-detail.png), [dependencies](screenshots/dependencies.png), [timeline](screenshots/timeline.png), [hypotheses](screenshots/hypotheses.png), [trace](screenshots/trace.png), [workflow replay](screenshots/workflow-replay.png), [approval package](screenshots/approval-package.png) and [phone](screenshots/mobile.png).
- [x] Locked backend, Ruff lint and format, 294 passing Python tests. TypeScript, Vite production build, Biome lint and Chrome capture passed. Vite reported client directive warnings from dependencies.
- [x] Default loopback launcher, docs, health and API verified. Test database kept separate.
- [ ] Docker image execution remains unverified. Local Docker daemon unavailable.
- [ ] Genuine provider compatibility, production connectors, blind cases, independent examination and full accessibility review remain open.
- [ ] Confirm organizer requirements, presentation and publication separately. No external submission performed.
