# Level 1 readiness checkpoint

## Implemented and checked locally

- Typed incident intake, read-only gateway, evidence persistence and offline
  adapters remain in place.
- Empty-state initial collection can start from one signal and an authorized
  catalog without a predefined operation sequence.
- The bounded OpenAI-compatible provider is connected to the actual
  investigation controller. Structured Outputs and configured JSON mode both
  receive local Pydantic validation; only mocked transport and injected
  providers were exercised in this checkpoint.
- Offline deterministic and simulated AI modes use that controller. Simulated
  mode is labelled and is not evidence of model quality.
- Model hypotheses remain provisional until deterministic evidence supports
  them. Ranked reads remain constrained to registered Gateway actions.
- Model calls, retries, conservative token estimates, provider usage and
  provider failure are bounded and recorded in checkpoints.
- Six synthetic pairs (12 runs) verify evidence-dependent eligible action
  changes. Timeline and observed dependency evidence are included in action
  context and covered by tests.
- Existing scheduler prerequisite diagnosis is replay-verified and conservative.
- Existing visible synthetic v1 results remain preserved.
- No Level 2 remediation operation was added.

## Open readiness gaps

- Genuine external model execution and provider-specific schema compatibility.
- Generalized causal verification outside the scheduler prerequisite pattern.
- A larger, independently authored and properly held-out evaluation set.
- Live local service retrieval; current demonstration uses synthetic catalog
  files, and provider/GCP execution was not attempted.
- Broad prompt-injection resistance, calibrated confidence, a large blind
  evaluation and live GCP integration.

Block A is ready for the next engineering block with external model
verification pending. Passing local tests does not establish competition
accuracy or production GCP compatibility.
