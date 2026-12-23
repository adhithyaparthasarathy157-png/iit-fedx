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

A scheduler failure can explain a blocked task when the same resource,
pipeline, DAG and run identify a failed prerequisite and its later dependent.
The second record must explicitly attribute blockage to its only upstream
task. A unique pair must account for all supporting observations. Other
candidates, opposing records, correlation conflicts, gaps or interrupted
collection prevent verification. The report links the two observed stages
by evidence ID. This verifies the immediate operational cause under the
scheduler's declared semantics. The initiating defect stays unknown.

Other mechanisms remain alternatives. The assessment distinguishes trusted
health checks, recovery, quality and configured metric symptoms. Column changes
can support a contract hypothesis. Configuration, code, logs and historical
narratives cannot establish a cause by timing or textual resemblance.
A disputed claim carries opposing IDs. An inconclusive link lacks enough
evidence to resolve it. Unverified candidates are inferences. Confidence is
unknown without candidates, low for unresolved alternatives and medium for
one supported local mechanism. High would require independent corroboration
beyond the current offline rule. There are no calibrated probabilities.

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

The report minimizes intake text, preserves command-free next checks and
requires review for unresolved incidents. A controller stop never certifies
the underlying defect. Real source reliability and live clock quality remain
unverified. See `tests/test_diagnosis.py` for the offline acceptance cases.
