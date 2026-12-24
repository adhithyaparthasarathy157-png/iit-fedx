# Skill application record

The available native skill catalog included the global `C:\Users\Adhithya\.agents\skills`
root and Codex-provided skills. Specialist instructions were read selectively;
the full library was not loaded. The developer-supplied global instructions
also require applying Karpathy Guidelines.

| Skill (runtime available; instructions read) | Application and decision | Files/checks |
| --- | --- | --- |
| `karpathy-guidelines` | Keep scope focused, preserve fixtures, avoid a LangGraph rewrite, and report unverified behavior. | Controller/provider changes, docs, complete suite and lint. |
| `local-custom-software-architecture` | Preserve the Gateway/controller boundary and avoid duplicate orchestration. | `app/workflow/controller.py`, `app/workflow/reasoning_runtime.py`. |
| `local-custom-agent-engineering` | Keep model responses proposals; validate bounded inputs, authority and recovery in the real controller. | Runtime reasoning integration tests. |
| `local-custom-langchain-langgraph` | Reuse typed provider/state contracts; no graph rewrite was justified. | Provider/controller contracts and recovery tests. |
| `local-custom-secure-coding` | Treat retrieved text and model output as untrusted; validate IDs and keep HTTPS except loopback. | Context builder, provider transport and security tests. |
| `local-custom-secret-protection` | Keep credentials as `SecretStr`, environment-only, and exclude response bodies from errors. | Settings, provider tests and `.env.example`. |
| `local-custom-observability` | Record explicit mode, provider/model, retry count and reported versus estimated use without raw prompts. | `ReasoningRecord`, usage counters and runtime docs. |
| `local-custom-testing-debugging` | Use synthetic provider responses, paired evidence conditions and complete regression checks. | `tests/test_runtime_reasoning.py` and full suite. |
| `local-custom-code-review-refactoring` | Keep edits localized and inspect the whole diff before checkpointing. | Block A diff, Ruff and `git diff --check`. |
| `local-custom-sqlite` | Preserve append-only checkpoint transactions and reconcile uncertain calls without replay. | SQLite checkpoint and recovery tests. |
| `bigquery-troubleshooting` | (available/read) Separate job, schema and permission evidence; preserve resource scope and avoid causal overclaims. | Synthetic scoped context; no live GCP operation. |
| `managed-airflow-dag-troubleshooting` | (available/read) Distinguish upstream failure from downstream `upstream_failed` symptoms and preserve execution identity. | Dependency context and SRE interpretation tests. |
| `langchain-eval-engineering` | (available/read) Use trajectory pairs and independent action expectations; label visible synthetic results accurately. | Six paired controller scenarios; no external judge. |

`bigquery-troubleshooting` was reviewed and applied as transferable guidance:
separate job/schema/permission evidence, preserve resource scope, and avoid
claiming query causality from downstream symptoms. No BigQuery connector,
credentials or external cloud operations exist, so no live GCP call was made.

`managed-airflow-dag-troubleshooting` was applied to distinguishing an
upstream failure from downstream `upstream_failed` symptoms and to keeping
dependency edges evidential rather than causal. No Airflow commands or
external operations ran.

`langchain-eval-engineering` informed paired trajectory checks, independent
expected action assertions and the distinction between visible synthetic
fixtures and blind evaluation. The six pairs evaluate controller actions,
not LLM reasoning quality. No LangChain evaluation service or external judge
was configured.
