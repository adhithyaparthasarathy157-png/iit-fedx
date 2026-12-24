# Usage declaration

## Runtime scope

These totals cover the five saved browser investigations only. The capture used the Windows launcher on loopback port 8019 with an empty temporary SQLite database, default settings, synthetic local sources and one initial read allowance. The UI downloaded both report formats and the examination script saved each corresponding trace. Each trace contains sanitized tool records and decision summaries.

| Case | Human report | JSON | Trace | Calls | Distinct facts |
| --- | --- | --- | --- | ---: | ---: |
| Schema | [Read](sample-reports/schema.md) | [Data](sample-reports/schema.json) | [Calls](investigation-traces/schema.json) | 2 | 3 |
| Upstream | [Read](sample-reports/upstream.md) | [Data](sample-reports/upstream.json) | [Calls](investigation-traces/upstream.json) | 3 | 5 |
| Permission | [Read](sample-reports/permission.md) | [Data](sample-reports/permission.json) | [Calls](investigation-traces/permission.json) | 1 | 1 |
| False alarm | [Read](sample-reports/false-alarm.md) | [Data](sample-reports/false-alarm.json) | [Calls](investigation-traces/false-alarm.json) | 1 | 1 |
| Insufficient | [Read](sample-reports/insufficient.md) | [Data](sample-reports/insufficient.json) | [Calls](investigation-traces/insufficient.json) | 1 | 0 |
| **Total** | | | | **8** | **10** |

- **Offline deterministic** ran all five. No model, model version, prompt or seed applied. The traces record zero model calls and zero reported or estimated model tokens. The eight reads comprise three log reads, one schema read, one pipeline read, two dependency reads and one cloud-export read. All data was local.
- **Simulation**, separately verified through one additional schema run per browser pass, used `simulated-action-policy-v1`. One observed run recorded two tool calls, one simulated provider attempt, 1,828 estimated tokens and zero provider-reported tokens. This is a local policy with no inference service or billable tokens. Repeated tests and custom runs are excluded from the five-case total.
- **AI-assisted** was unconfigured and disabled. No genuine provider call was made. No live model ID, release, reported token count or performance measurement is available. Model seed was unset. The default fallback policy is stop.
- The controller's structured context schema is `block-a-v1`. Its [instruction](../../app/workflow/controller.py) has no separately published template version. The Git revision of that file identifies the implementation. No private reasoning, raw model prompts or credentials are supplied.
- Default run ceilings are 12 iterations, 40 tool calls, 12 model calls, 900 seconds and 50,000 tokens. See [runtime AI notes](../runtime-ai.md). No production cloud account, external model service or hosted telemetry service participated in these samples.

## Development and attribution

OpenAI Codex assisted implementation, testing, examination and documentation. Development tools included local skills, documentation lookup including Context7, npm downloads, uv, Git and Playwright with Chrome. Development model release, aggregate development calls, token consumption, cost and seeds are unknown. These are separate from the application's usage.

Direct dependency versions and transitive metadata are pinned in [uv.lock](../../uv.lock) and [package-lock.json](../../frontend/package-lock.json). The following licenses are from installed package metadata.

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
