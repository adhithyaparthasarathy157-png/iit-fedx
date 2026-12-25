# Autonomous first collection

`app.demo_autonomous` demonstrates the offline single-signal path. It creates a
synthetic source catalog, validates one signal, and invokes `discover_initial`
when no reads have been performed. Every observation still goes through the
authorized Gateway, which records provenance and enforces the read budget.

The collector starts from the signal resource and policy window. After each
read it reassesses persisted evidence and ranks the next source against the
candidate mechanisms. A confirmed, classified symptom can therefore prioritize
a specific operation such as schema or configuration inspection. When the
evidence does not support a candidate yet, it uses a bounded catalog fallback.
For multiple authorized resources, dependency discovery is prioritized so
subsequent reads can follow observed edges into that scope. Attempted resources
are not reread without a new selector or a different resource.

This is deterministic source selection, not model-driven discovery. The
fallback still uses a small trusted operation order, and the maximum initial
read count is five. The visible Phase 4 benchmark constrains initial reads to
two, so its score does not measure the application's default five-read
configuration. Neither local synthetic source set establishes live cloud
coverage or blind generalization.

The primary benchmark does not pass each case's stored `reads` list into
`prepare`; those lists remain historical fixture context. Tests and explicit
component demonstrations may execute scripted reads.

Run with `uv run --locked python -m app.demo_autonomous`.

For a live local read, run `uv run --locked python -m app.demo_live_service`.
It starts a temporary GET-only synthetic telemetry server on an OS-assigned
loopback port, registers a client pinned to that address, performs a fresh
single-signal investigation through the existing Gateway, verifies the report,
then shuts the service down. The server exposes only pipeline events. It is not
a GCP connector or production deployment.
