# Local examination and submission checklist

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
- [x] [Empty](screenshots/empty-dashboard.png) and [populated](screenshots/dashboard.png) dashboards, [new investigation](screenshots/new-investigation.png), [overview](screenshots/overview.png), [causal chain](screenshots/causal-chain.png), [evidence](screenshots/evidence.png), [drawer](screenshots/evidence-detail.png), [dependencies](screenshots/dependencies.png), [timeline](screenshots/timeline.png), [hypotheses](screenshots/hypotheses.png), [trace](screenshots/trace.png) and [phone](screenshots/mobile.png).
- [x] Locked backend, Ruff lint and format, 294 passing Python tests. TypeScript, Vite production build, Biome lint and Chrome capture passed. Vite reported client directive warnings from dependencies.
- [x] Default loopback launcher, docs, health and API verified. Test database kept separate.
- [ ] Docker image execution remains unverified. Local Docker daemon unavailable.
- [ ] Genuine provider compatibility, production connectors, blind cases, independent examination and full accessibility review remain open.
- [ ] Confirm organizer requirements, presentation and publication separately. No external submission performed.
