# Skill application record

The available native skill catalog included the global `C:\Users\Adhithya\.agents\skills`
root and Codex-provided skills. Specialist instructions were read selectively;
the full library was not loaded. The developer-supplied global instructions
also require applying Karpathy Guidelines.

| Skill | Application and decision | Files/checks |
| --- | --- | --- |
| `karpathy-guidelines` | Keep the first scan bounded, preserve old fixtures, avoid a LangGraph rewrite without evidence, and report unverified areas. | New implementation and this report; complete suite and lint. |
| `local-custom-software-architecture` | Preserve the existing Gateway/controller boundary; avoid duplicated orchestration. | `app/workflow/discovery.py`, `app/providers/openai_compatible.py`, Audit 03. |
| `local-custom-secure-coding` | Treat model output as untrusted; validate schema, do not expose unrestricted tools, require HTTPS except loopback. | Provider contract tests; `ruff` and pytest. |
| `local-custom-secret-protection` | Store credential as `SecretStr`, source it from environment, do not include provider response bodies in errors. | Settings, provider tests, `.env.example`. |
| `local-custom-observability` | Keep usage values provider-reported; do not claim telemetry or model use for offline runs. | Provider response usage and documentation. |
| `local-custom-testing-debugging` | Reproduce baseline, use synthetic provider replies and temporary benchmark stores, assert bounded behavior. | Provider tests, benchmark and full test suite. |
| `langchain-eval-engineering` | Separate runtime inputs from answers and report the visible held-out split as synthetic, not blind. | `evaluation/benchmark.py`, `tests/test_benchmark.py`, Audit 04. |
| `managed-airflow-dag-troubleshooting` | Distinguish a downstream upstream-failed marker from the prerequisite's initiating defect. | Audit 04 and `app/workflow/diagnose.py` review. |

`bigquery-troubleshooting` was reviewed for its bounded comparison workflow,
untrusted telemetry guidance, and explicit scope/permission checks. It was not
applied to implementation because this project has no authorized GCP connector
or credentials, and the task prohibits external cloud operations. It did not
justify a speculative BigQuery integration.

`managed-airflow-dag-troubleshooting` was applied only to the scheduler causal
interpretation described above; no Airflow commands or external operations ran.

`langchain-eval-engineering` informed the distinction between visible synthetic
held-out fixtures and genuinely blind evaluation. No LangChain evaluation
service or external judge was configured.
