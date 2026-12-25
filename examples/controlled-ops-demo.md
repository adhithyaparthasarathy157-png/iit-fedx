# Controlled local operational demonstration

This demonstration runs a separate shipment processor against a disposable
SQLite database. The producer executes a successful transformation, renames a
column, then observes the resulting SQLite query failure and leaves the
disposable database in that failed state. It records actual run logs and
snapshots the schema by querying SQLite before and after the change. NEXUS reads the producer's
generated catalog through its existing scoped, read-only catalog gateway. It
does not open the producer database or change the producer's files.

The report is derived from retrieved records. A shared job correlation links
the successful baseline, schema revisions and failure. This is a
controlled local demonstration using a synthetic producer, not a production
cloud integration.

## Start the producer and NEXUS

From the repository root in PowerShell, prepare a new disposable directory:

```powershell
$demoDir = Join-Path $env:TEMP 'nexus-controlled-ops-demo'
.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode prepare
```

In a second PowerShell window, configure NEXUS to read only that generated
catalog, then start the app:

```powershell
$env:INCIDENT_INTELLIGENCE_SOURCE_CATALOG_PATH = Join-Path $demoDir 'catalog'
$env:INCIDENT_INTELLIGENCE_DATABASE_PATH = Join-Path $demoDir 'nexus.sqlite'
$env:INCIDENT_INTELLIGENCE_REASONING_MODE = 'offline_deterministic'
$env:INCIDENT_INTELLIGENCE_MODEL_PROVIDER = 'mock'
.\scripts\start.ps1 -Port 8019
```

After Uvicorn reports ready, submit one signal using the first terminal:

```powershell
.venv\Scripts\python.exe examples\controlled_ops_demo.py --workdir $demoDir --mode investigate --nexus-url http://127.0.0.1:8019
```

The command checks that the report confirms a schema-contract failure, cites
retrieved failure evidence, and verifies a root cause from the
observed schema history. Open the investigation in the local NEXUS UI to
inspect its evidence, workflow replay, Level 2 recommendation, risk, validation,
rollback considerations, and approval package. Human review remains a final
decision boundary; approving or rejecting is optional. No operational action
is performed.

For a fresh run, stop NEXUS, use a new `$demoDir`, prepare again, and restart
with the new catalog path. The processor and its SQLite database are separate
from NEXUS's review database. The NEXUS catalog reader only reads the generated
JSON and JSONL files.
