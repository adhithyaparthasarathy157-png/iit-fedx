# Offline data-source adapters

Run the sample from the repository root after the locked environment is synced.

```powershell
uv --cache-dir .uv-cache --offline run --locked python -m app.demo_adapters
```

The demo creates a temporary SQLite store outside the dataset root. It
checks 13 calls, 19 unique facts and references, two occurrences of one
masked log, upstream and downstream reads, unavailable archive handling,
chronological ordering and persistence after reopening. It produces no
incident decision. The original fixture demo is `python -m app.demo`.

## Trusted startup

See [app/demo_adapters.py](../app/demo_adapters.py) for complete composition.
Pass an application-selected local directory to `Catalog.load(root)`.
Call `catalog.register(registry, root, database_path)` before creating a
Gateway. Use the same root and actual SQLite path at registration. Each
root can have its own catalog. Source IDs must be unique in the registry.
Only expose Gateway.execute and approved logical aliases to an investigator.

The [manifest](../evaluation/datasets/sample_platform/manifest.json)
contains a sources array of 1–128 entries. For example,

```json
{
  "sources": [{
    "source": "parcel_metrics",
    "category": "metrics",
    "resources": ["tracking", "reports", "transform"],
    "format": "csv",
    "location": "metrics.csv",
    "version": "v1",
    "mapping": {"metric": "name"},
    "timezone": "UTC",
    "timeout": 3,
    "available": true
  }]
}
```

Source and resource aliases start with a letter and contain up to 64 ASCII
letters, digits, underscores or hyphens. Category determines the sole
operation, capability, available fields and allowed query model in
[SCHEMAS](../app/adapters/models.py). Version identifies the export schema.
A snapshot version is a separate row field. Mapping translates canonical
field names to exact top-level input keys. Unknown input columns are
excluded. Mapping keys must be declared fields and cannot alias one another.
The last four settings in the example are optional. The per-reader timeout
defaults to three seconds with a maximum of 30.

Locations use slash-separated relative names with matching data extensions.
The app checks resolved containment at load, registration and read time,
including link targets. Keep the root local, read-only and inaccessible to
untrusted writers. Path checks cannot prevent a concurrent privileged link
swap or identify hard-linked copies. Keep databases, secrets, benchmarks,
ground truth and unrelated exports outside the root. Only ingest approved
exports, including reviewed nested metadata and excerpts. No directory
discovery or credential acquisition occurs.

## Input and normalization

Use UTF-8 with optional BOM. JSON accepts a single object or array. Set
`records_key` to extract an array from an envelope such as the sample
schema snapshots. JSONL and NDJSON use one object per nonblank line.
CSV requires unique headers. Empty cells are absent. Encode numbers,
booleans, nested objects and lists in typed CSV columns as JSON, including
JSON string literals for textual quality values. Plain identifiers are
strings. Nest request and trace IDs in a `correlations` object.

Each row requires `resource`. Optional common fields include `id`,
`timestamp`, `metadata` and `correlations`. Use ISO date-times with
an explicit offset or Z. A trusted UTC or signed HH:MM fixed offset can
resolve naive source times. Named zones and DST inference are unsupported.
Supply explicit offsets across daylight-saving transitions. Pipeline
started and ended fields are normalized independently. Missing event time
remains absent and receives a warning. Retrieval time is gateway-owned.

## Synthetic shipment platform

The ten files contain 34 rows across ingestion, tracking, raw_shipments,
transform, warehouse and reports. An additional disabled archive has no rows.
The sample mixes independent activity with repeated warnings and untrusted
text. It supplies no current-incident labels.

| Operation | Rows | Canonical observations | Additional exact selectors |
| --- | ---: | --- | --- |
| logs | 6 | message, severity, error_code, payload | severity |
| metrics | 5 | metric, finite value, unit, labels | metric |
| schema | 2 | dataset, table, version, columns with type, nullability and constraints, contract | version |
| pipelines | 4 | pipeline, dag, run, task, status, started, ended, retry, upstream, downstream, resources, message | common |
| repository | 2 | commit, parents, files, message, excerpt, diff, deployments | commit, file |
| configuration | 2 | version, environment, settings, changes | version |
| dependencies | 5 | resource supplies target, relationship, optional metadata | direction |
| cloud | 3 | kind, service, status, job, details, message | common |
| quality | 3 | check, observed, expected, threshold, outcome | common |
| incidents | 2 | incident, affected, symptoms, diagnosis, resolution | common |

A zero metric is a measurement. Missing required values invalidate a row.
Status retains its source spelling alongside a case-folded pipeline status.
Quality outcomes and thresholds come only from the source. Historical
records carry `historical_context=true`. Any past diagnosis or resolution
is untrusted context. Cloud examples map jobId to job without a cloud client.

## Gateway queries

```python
result = gateway.execute(
    ToolRequest(
        investigation_id=state.investigation_id,
        tool_id="parcel_logs",
        operation="logs",
        resource="tracking",
        parameters={
            "severity": "WARN",
            "start": "2026-05-04T08:02:00Z",
            "end": "2026-05-04T08:04:00Z",
            "limit": 1,
            "offset": 0,
        },
    )
)
```

Use the imports and initialization in the demo. Both source and gateway
scopes must authorize the resource. Dependency reads require both endpoints
in scope. Direction upstream finds providers of the selected target,
downstream finds consumers of the selected provider, and both is the default.
Only direct edges are read. Cycles never trigger traversal. Independent
duplicate edges remain separate observations. A disconnected node yields
an empty page.

Common selectors combine by intersection. Start is inclusive and end is
exclusive. Both require offsets. Time filters exclude undated rows.
Correlation matches an exact correlation value. Event ID accepts the
generated event UUID or a scalar native key. Matching is case-sensitive.
Sort order is ascending UTC time, missing times last, then source position.
Offset is zero-based up to 10,000. Limit defaults to 100 and accepts 1–1000,
subject to gateway limits. Use the returned next_offset with identical
filters on unchanged files. Each page consumes a new authorized attempt.
There is no cache or cross-request file snapshot.

## Identity and evidence

Audit 02 restricts date-times to calendar dates with hours and minutes,
optional seconds and up to six fractional digits. Offsets must use valid
hours and minutes. Structured offline JSON is masked by field before
canonical serialization. Changed facts sharing an event ID are retained
in storage. Assessment flags ambiguous eligible revisions and excludes
them from persistence calculations.

Source id takes priority when supplied as the row's `id`. Otherwise use
commit, historical incident ID, environment plus configuration version, or
dataset plus table plus schema version where applicable. Supply explicit
unique IDs for repeated snapshots or ticket revisions. Duplicate native keys
within a resource count as invalid after the first valid occurrence.
Other rows use the SHA-256 digest of the original file bytes and one-based
record position. Any file edit, including reordering, can change all fallback
IDs. A deterministic UUID namespaces the key by logical source and provider
resource. Keep each source alias bound to one stable namespace.

The existing gateway mints independent evidence and call IDs. The logical
locator includes source and event UUID only. Provenance contains the
category, version, configured timezone, position, identity method, warnings
and normalized fields. Use structured fields for correlation. Diagnostic
text is filtered for display. Evidence deduplication remains scoped to the
investigation and queried resource, locator, event, time and sanitized
content. The first stored metadata snapshot survives subsequent retrievals.

## Limits and failure behavior

- Manifest size is capped at 256 KiB. Each selected file is read with a
  2 MiB ceiling. The parser accepts up to 10,000 records, 8,192 characters
  per string, nesting depth 12 and 32 KiB per normalized row.
- Empty input succeeds. Recoverable malformed rows count toward
  invalid_records in the result and call audit. Even an entirely invalid
  set of individually parseable rows returns partial with zero evidence.
  The count covers the scan and can recur on later pages. A valid prefix
  with more matches sets truncated and next_offset.
- Missing, disabled or unreadable sources return source_unavailable.
  Broken file framing or encoding returns invalid_dataset. File and row
  count overflows return dataset_too_large. An oversized wire response
  returns response_too_large without evidence. Reduce the page limit.
- Invalid filters and scope violations are denied before charging. Reader
  errors and timeouts consume a reservation. Workers check deadlines during
  normalization and page production. Blocking I/O, individual parser calls
  and SQLite commits cannot be forcibly interrupted. Late results are
  discarded. The process retains its eight-worker cap.
- Audit parameters store limit and offset only. The gateway sanitizes
  metadata before persistence and returns references. Never log raw batches.
  Regex masking can miss arbitrary sensitive values. Source text cannot
  change operations, execute code or modify budgets. Use reviewed, minimized
  inputs and treat every retrieved field as untrusted in future prompts.

## Extending the system

For another export in an existing category, add a trusted source entry and
test its mappings and scope. For a new category, define a typed Row and
Query, register them in SCHEMAS, map a read capability and evidence type
in OPERATIONS, and add only the required conversion, identity and selector
rules. Test denial, malformed input, pagination, deadlines and persistence.

A live connector would require independent credential isolation, server-side
read permissions, destination allowlists, native cancellation, bounded
streaming and reviewed privacy controls. It must return validated batches
through the same gateway. No live connector ships with these adapters.
