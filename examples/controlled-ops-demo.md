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

From the repository root in PowerShell, run one command:

```powershell
.\scripts\start-controlled-demo.ps1
```

The launcher prepares a fresh uniquely named directory under `$env:TEMP`,
builds the application, starts NEXUS on loopback port 8019, waits for `/health`,
and submits exactly one signal. It leaves NEXUS running for examination. To
choose another free port, pass `-Port 8021`. Each run uses a new producer and
review database, so a prior run is not overwritten.

The launcher explicitly selects offline deterministic reasoning, the mock
provider configuration, and an empty API-key value for the child application
process. It does not read a model credential from the environment or `.env`,
and it makes no external model request. The report's diagnosis comes from the
retrieved source records.

The command checks that the report confirms a schema-contract failure, cites
retrieved failure evidence, and verifies a root cause from the
observed schema history. Open the investigation in the local NEXUS UI to
inspect its evidence, workflow replay, Level 2 recommendation, risk, validation,
rollback considerations, and approval package. Human review remains a final
decision boundary; approving or rejecting is optional. No operational action
is performed.

For a fresh run, stop NEXUS and run the launcher again. The processor and its
SQLite database are separate from NEXUS's review database. The NEXUS catalog
reader only reads the generated JSON and JSONL files. The launcher prints the
generated directory and server log paths for inspection.
