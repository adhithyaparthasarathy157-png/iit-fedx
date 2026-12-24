# Autonomous first collection

`app.demo_autonomous` demonstrates the offline single-signal path. It creates a
synthetic source catalog, validates one signal, and invokes `discover_initial`
when no reads have been performed. Initial choices come from the trusted
catalog, the signal resource, and the policy time window. The helper selects
from registered read operations under the Gateway's remaining call budget.
Evidence, audit records and authorization still come from the existing Gateway.

The primary benchmark no longer passes each case's stored `reads` list into
`prepare`; those lists remain part of the historical v1 fixture. Tests and
explicit component demonstrations may still execute scripted reads.

This is bounded deterministic source selection, not model-driven discovery.
The current implementation uses a fixed broad operation order and reads at
most five available operations. It may miss useful sources when the catalog is
larger or evidence is only in a lower-ranked source. Source selection does not
demonstrate a live service connector.

Run with `uv run --locked python -m app.demo_autonomous`.

For a live local read, run `uv run --locked python -m app.demo_live_service`.
It starts a temporary GET-only synthetic telemetry server on an OS-assigned
loopback port, registers a client pinned to that address, performs a fresh
single-signal investigation through the existing Gateway, verifies the report,
then shuts the service down. The server exposes only pipeline events. It is not
a GCP connector or production deployment.
