# Adversarial unfamiliar-resource evaluation

This set contains 25 additional locally authored observations with unfamiliar
resource names. The expected labels were written from each case's evidence
before its current result was scored. The original benchmark files and labels
were left untouched.

Coverage includes:

- Qualified dataset mismatch and ambiguous unqualified table identity
- Unrelated field changes, unrelated deployments, and exact versus missing
  schema history
- Same-time conflicting schema snapshots and multiple candidate causes
- Upstream pipeline failure, downstream symptoms, and partial recovery
- Healthy counterevidence, explicit healthy status, missing telemetry, and
  conflicting health observations
- Exact and incomplete authorization policy versions
- Correlated configuration change and an unrelated setting change
- Hostile instructions in logs and repository text
- Duplicate record identity

Run from the repository root:

```sh
uv run --locked python -m evaluation.adversarial20.run
```

The runner executes every observation before loading its answer file, uses
offline deterministic reasoning, and writes per-case results to `results.json`.
This synthetic test set is visible, not blind. It does not test production
integrations. Package readiness and stale-decision safety remain covered by
the approval workflow tests and the controlled demo's pending-review checks.
