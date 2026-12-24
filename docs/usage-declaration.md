# Usage declaration

The verification runs for this checkpoint used no hosted model, model API,
GCP service, or external investigation source. The offline workflow reported
zero model calls. The provider transport was tested against synthetic in-memory
responses; those tests are not model usage. Model provider/version, prompt
template/hash, seed, and token totals are therefore **not applicable** to these
runs. Tool counts belong to each investigation report and are not combined
across demos. The live demonstration used a temporary loopback-only synthetic
HTTP telemetry service and one Gateway tool call.

For any future configured model run, record the actual provider-returned model
ID and token counts, prompt/configuration version, seed if supplied, tool
requests/outcomes, timing, and external services. Never include credentials or
private incident content in the declaration.
