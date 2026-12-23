# Tasks 07 and 08 · Engineering verification

23 December 2026, Windows, PowerShell, local project environment.
Run from the nested incident-intelligence directory. Times use a stopwatch
around each listed command or group. Exit is the last native process code.
The starting branch was master at 9f010ce9b4fe37ee3afa6cc408246fa4135446b3.
Eight modified and five untracked Task 06 files were present, none staged.
The local .git/pre-task07-9f010ce.tar snapshot matched all 94 files byte for byte.

Task 07 added 24 tests. The first graph run failed three cases because
identical edge content retrieved from both ends was treated as revisions.
After grouping identical observations, 24 passed. The complete 193-test
suite passed before Task 08 started on the same uncommitted tree.
Task 08 added 33 tests. The eight privacy failures below were reproduced,
repaired and rerun. Every prior test is retained. The security and reliability
subsets overlap the complete suite. These are engineering checks only.

### base7

```powershell
uv --cache-dir .uv-cache --offline run --locked pytest -q --tb=short
```

169 passed in 16.61s. Wall time 19.072 s, exit 0.

### accept7

```powershell
.venv/Scripts/ruff check .; Write-Output "lint=$LASTEXITCODE"; .venv/Scripts/python -m app.demo_diagnosis | Select-String 'resolution|root_cause_description|status.*potential';Write-Output "demo=$LASTEXITCODE";uv --cache-dir .uv-cache --offline run --locked pytest -q --tb=short
```

193 passed in 19.51s. Wall time 23.452 s, exit 0.

### find8

```powershell
.venv/Scripts/python -m pytest -q tests/test_privacy.py --tb=no
```

8 failed, 16 passed in 1.06s. Wall time 3.656 s, exit 1.

### fixed8

```powershell
.venv/Scripts/ruff format app/workflow/diagnose.py app/workflow/reconstruction.py app/workflow/controller.py tests/test_privacy.py evaluation/benchmark.py; .venv/Scripts/ruff check app/workflow/diagnose.py app/workflow/reconstruction.py app/workflow/controller.py tests/test_privacy.py evaluation/benchmark.py --fix --output-format concise;.venv/Scripts/python -m pytest -q tests/test_privacy.py tests/test_diagnosis.py --tb=short
```

48 passed in 3.44s. Wall time 7.284 s, exit 0.

### bench8res

```powershell
.venv/Scripts/python -m evaluation.benchmark | Set-Content -Encoding ascii evaluation/v1/results.json
```

24 cases run twice, saved JSON. Wall time 7.667 s, exit 0.

### suite

```powershell
uv --cache-dir .uv-cache --offline run --locked pytest -q --tb=short
```

226 passed in 31.95s. Wall time 34.589 s, exit 0.

### security

```powershell
.venv/Scripts/python -m pytest -q tests/test_privacy.py tests/unit/test_security.py tests/unit/test_provider.py tests/test_planning.py -k 'advisory or security or provider or privacy or model_budget' --tb=short
```

41 passed, 17 deselected in 2.33s. Wall time 4.676 s, exit 0.

### reliability

```powershell
.venv/Scripts/python -m pytest -q tests/test_resilience.py tests/test_controller.py tests/test_pipeline.py --tb=short
```

63 passed in 12.06s. Wall time 14.456 s, exit 0.

### sqlite

```powershell
.venv/Scripts/python -m pytest -q tests/test_controller.py::test_rollback_and_recovery_after_gateway tests/test_planning.py::test_migration_reload_rollback
```

2 passed in 0.56s. Wall time 2.907 s, exit 0.

### diagnosis

```powershell
.venv/Scripts/python -m pytest -q tests/test_diagnosis.py --tb=short
```

24 passed in 2.96s. Wall time 5.094 s, exit 0.

### evaluation

```powershell
.venv/Scripts/python -m pytest -q tests/test_benchmark.py --tb=short
```

3 passed in 6.14s. Wall time 8.388 s, exit 0.

### lock

```powershell
uv --cache-dir .uv-cache --offline lock --check
```

60 packages resolved. Wall time 0.092 s, exit 0.

### pip

```powershell
uv --cache-dir .uv-cache --offline pip check
```

56 packages checked, compatible. Wall time 0.073 s, exit 0.

### lint

```powershell
.venv/Scripts/ruff check .
```

All checks passed. Wall time 0.051 s, exit 0.

### format

```powershell
.venv/Scripts/ruff format --check .
```

One pre-existing Markdown example in docs/data-source-adapters.md. Wall time 0.096 s, exit 1.

### pythonformat

```powershell
.venv/Scripts/ruff format --check app tests evaluation
```

73 Python files formatted. Wall time 0.037 s, exit 0.

### demo

```powershell
.venv/Scripts/python -m app.demo
```

4 calls, 3 facts, masked log. Wall time 0.740 s, exit 0.

### demo_adapters

```powershell
.venv/Scripts/python -m app.demo_adapters
```

13 calls, 19 facts, chronological. Wall time 1.074 s, exit 0.

### demo_assessment

```powershell
.venv/Scripts/python -m app.demo_assessment
```

Confirmed, false alarm and inconclusive. Wall time 0.873 s, exit 0.

### demo_planning

```powershell
.venv/Scripts/python -m app.demo_planning
```

Two mechanisms and three proposed reads. Wall time 0.776 s, exit 0.

### demo_investigation

```powershell
.venv/Scripts/python -m app.demo_investigation
```

Three reads, uncertain low_value. Wall time 0.858 s, exit 0.

### demo_diagnosis

```powershell
.venv/Scripts/python -m app.demo_diagnosis | Select-String 'resolution|root_cause_description|status.*potential|unknown_stages'
```

Supported scheduler link, potential downstream impact. Wall time 0.948 s, exit 0.

### health

```powershell
.venv/Scripts/python -c "from app.main import app;from fastapi.testclient import TestClient;r=TestClient(app).get('/health');print(r.status_code,r.json());assert r.status_code==200"
```

TestClient GET /health returned 200. Wall time 1.193 s, exit 0.

### diff

```powershell
git diff --check
```

Line-ending notices only. Wall time 0.057 s, exit 0.

The repository-wide format failure is confined to an unchanged fenced
Python example at docs/data-source-adapters.md line 110. No application
formatting issues were reported. No independent audit, live provider,
cloud integration or production benchmark ran. See [evaluation](evaluation.md)
and [risk register](security-reliability.md).
