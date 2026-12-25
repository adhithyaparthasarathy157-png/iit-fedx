# Usage declaration

## Runtime scope

These totals cover six saved synthetic browser investigations only. The capture used the local Windows application on loopback port 8019 with an empty temporary SQLite database, default settings and synthetic local sources. The UI downloaded both report formats and the examination script saved each corresponding trace. Each trace contains sanitized tool records and decision summaries. A custom signal, one uploaded CSV and a separate simulation run were also exercised, but are excluded from these six offline samples.

| Case | Human report | JSON | Trace | Calls | Distinct facts |
| --- | --- | --- | --- | ---: | ---: |
| Schema | [Read](submission/sample-reports/schema.md) | [Data](submission/sample-reports/schema.json) | [Calls](submission/investigation-traces/schema.json) | 5 | 8 |
| Upstream | [Read](submission/sample-reports/upstream.md) | [Data](submission/sample-reports/upstream.json) | [Calls](submission/investigation-traces/upstream.json) | 5 | 8 |
| Permission | [Read](submission/sample-reports/permission.md) | [Data](submission/sample-reports/permission.json) | [Calls](submission/investigation-traces/permission.json) | 4 | 5 |
| Deployment | [Read](submission/sample-reports/deployment.md) | [Data](submission/sample-reports/deployment.json) | [Calls](submission/investigation-traces/deployment.json) | 2 | 3 |
| False alarm | [Read](submission/sample-reports/false-alarm.md) | [Data](submission/sample-reports/false-alarm.json) | [Calls](submission/investigation-traces/false-alarm.json) | 1 | 3 |
| Insufficient | [Read](submission/sample-reports/insufficient.md) | [Data](submission/sample-reports/insufficient.json) | [Calls](submission/investigation-traces/insufficient.json) | 1 | 0 |
| **Total** | | | | **18** | **27** |

- **Offline deterministic** ran all six. No model, model version, prompt or seed applied. The traces record zero model calls and zero reported or estimated model tokens. There were 18 read calls and 27 distinct evidence records across the six reports. All data was local.
- **Simulation**, separately verified through a schema run, used `simulated-action-policy-v1`. That observed run recorded six tool calls, three simulated model calls, 11,387 estimated tokens and zero provider-reported tokens. This is a local policy with no inference service or billable tokens. Repeated tests and custom runs are excluded from the six-case table.
- The opt-in live-file UI journey used one synthetic JSONL error record and produced one retrieved evidence record. It used no model, external service or production telemetry.
- **AI-assisted** was unconfigured and disabled. No genuine provider call was made. No live model ID, release, reported token count or performance measurement is available. Model seed was unset. The default fallback policy is stop.
- The controller's structured context schema is `block-a-v1`. Its [instruction](../app/workflow/controller.py) has no separately published template version. The Git revision of that file identifies the implementation. No private reasoning, raw model prompts or credentials are supplied.
- Default run ceilings are 12 iterations, 40 tool calls, 12 model calls, 900 seconds and 50,000 tokens. See [runtime AI notes](runtime-ai.md). No production cloud account, external model service or hosted telemetry service participated in these samples.

## Development and attribution

OpenAI Codex assisted implementation, testing, examination and documentation. Development tools included local skills, documentation lookup including Context7, npm downloads, uv, Git and Playwright with Chrome. Development model release, aggregate development calls, token consumption, cost and seeds are unknown. These are separate from the application's usage.

Direct dependency versions and transitive metadata are pinned in [uv.lock](../uv.lock) and [package-lock.json](../frontend/package-lock.json). The following licenses are from installed package metadata.

| Component | License |
| --- | --- |
| React and React DOM 19.3.1, React Router 7.18.8, React Flow 12.12.1, Vite 8.4.6, React type packages | MIT |
| Lucide React 0.577.0 | ISC |
| Inter distributed by Fontsource 5.3.2 | OFL-1.1 |
| TypeScript 5.9.3 and Playwright 1.66.1 | Apache-2.0 |
| Biome 2.6.12 and structlog 25.5.0 | MIT or Apache-2.0 |
| FastAPI 0.168.4, Pydantic 2.14.4, pydantic-settings 2.16.4, LangGraph 1.3.6, pytest 8.4.2, Ruff 0.17.8 | MIT |
| Uvicorn 0.58.0, NetworkX 3.6.1 and HTTPX 0.29.0 | BSD-3-Clause |

SQLite supplies local storage through Python's standard library. Retain third-party notices when distributing a build. The repository includes source, synthetic artifacts and dependency metadata. It excludes installed dependencies and compiled assets.

## Controlled local operational demonstration

One end-to-end run used the separate disposable shipment producer under
`output/controlled-ops-demo-v3/`. The producer wrote a local SQLite database,
two schema snapshots observed with `PRAGMA table_info`, and two correlated
execution log records. NEXUS read the generated JSON/JSONL catalog through its
existing local read-only catalog adapter. The persisted report recorded four
evidence references, two tool calls, zero model calls, zero tokens and a
verified schema-contract root cause. Its approval package passed all safety
checks and remained pending review. No external model or service participated.
These are synthetic local observations, not production telemetry.
