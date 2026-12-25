# Controlled local operations demonstration

This demo uses a standalone Python shipment processor and a disposable SQLite
database. The processor runs a successful transformation, changes its own test
schema to produce a real SQLite query failure, repairs that schema, and runs a
healthy transformation again. It writes actual run telemetry to a JSONL file.
NEXUS receives read access to that file through its configured local live-log
connector; it does not open or modify the processor database.

The live connector exposes logs only. NEXUS can verify a schema-contract
incident and recovery evidence, but it should leave the originating schema
change unverified because the connector does not expose schema history.

## Run

Choose an isolated temporary folder and prepare the processor:

```powershell
$demoDir = Join-Path $env:TEMP 'nexus-controlled-ops-demo'
.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode prepare
```

Start NEXUS with a disposable database and the printed telemetry path. For the
example path above:

```powershell
$env:INCIDENT_INTELLIGENCE_DATABASE_PATH = Join-Path $demoDir 'nexus.sqlite'
$env:INCIDENT_INTELLIGENCE_LIVE_LOG_PATH = Join-Path $demoDir 'processor.jsonl'
$env:INCIDENT_INTELLIGENCE_LIVE_LOG_RESOURCE = 'shipment-processor'
$env:INCIDENT_INTELLIGENCE_REASONING_MODE = 'offline_deterministic'
$env:INCIDENT_INTELLIGENCE_MODEL_PROVIDER = 'mock'
.\scripts\start.ps1 -Port 8019
```

In another terminal, send one signal through the existing live API:

```powershell
.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode investigate --nexus-url http://127.0.0.1:8019
```

The script checks for a confirmed schema-contract failure, preserved recovery
counterevidence, resolved evidence references, and an unresolved root cause.
This is an isolated local demonstration, not a production or external platform
integration.
