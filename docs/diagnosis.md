# Task 07 · Evidence-grounded diagnosis

Run `python -m app.demo_diagnosis` for a JSON report. Call
`diagnose(store, investigation_id, original_signal)` on a terminal checkpoint.
Use `verify_report(store, original_signal, report)` before accepting a serialized
report. Schema validation checks structure. Replay checks content including
claim text, evidence roles and identity against the full authorized snapshot.
The report is a derived view. SQLite retains calls, observations, plans and
checkpoints. Replaying the same checkpoint preserves identity, with a new
generation time. No evidence is fetched from source systems during replay.

## What can be verified

Two scheduler events can verify that a failed prerequisite blocked a later
task in the same resource, pipeline, DAG and run. Direct upstream identity,
ordering and compatible correlation IDs are required. Recovery or dispute
can invalidate this link. The initiating defect may remain unknown.
A prior explicit operation error can join that task through a shared job or
execution ID. A topology edge alone only establishes potential impact.

The verifier checks a removed column against a matching table and consumer
error, a changed setting against effective configuration and rejection,
an observed upstream outage against an edge and dependent failure, and an
explicit deployment regression against a revision and file. Multiple matches
or counterevidence withhold root verification. Only successfully retrieved,
time-scoped observations participate. A supported candidate can still be
provisional. An unknown cause remains explicit.

Confidence is ordinal. High requires a verified root with at least three
observations, multiple source types, limited alternatives and no recorded
gaps or contradictions. Medium allows a narrower supported relationship.
Low indicates weaker evidence. Insufficient means no verified mechanism.
Source types are a proxy for independence. The score is uncalibrated.
The API saves the verified report in SQLite v4. Replay excludes report
creation time and wall-clock duration from content comparison.

## Chronology and impact

Event, intake and gateway action clocks are distinct. UTC offsets normalize
on intake. Original precision is unknown. A missing timestamp produces only
a collection marker. Conflicting revisions, stale observations and clock
inconsistencies stay visible but are excluded from causal verification.
Identical edge observations through different endpoints share a timeline entry
and retain all references. Invalid adapter rows are reflected by the call
status and coverage gaps. Long observed gaps remain unexplained.

Downstream breadth-first traversal defaults to depth three and 24 nodes,
capped at eight and 64. It uses already retrieved edges within the Task 04
snapshot limits. Connectivity alone means potential impact. A downstream
failure can be observed without proving propagation. Propagation additionally
requires an earlier linked source failure, an explicit single upstream block,
matching execution identity and no successful counterexample. The first path
per resource governs classification. Uncollected edges remain unknown.
No upstream discovery, remediation or source changes occur here.

The report retains the sanitized intake, preserves command-free next checks and
requires review for unresolved incidents. A controller stop never certifies
the underlying defect. Real source reliability and live clock quality remain
unverified. See `tests/test_diagnosis.py` for the offline acceptance cases.
