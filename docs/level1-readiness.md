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
- Six distinct matched synthetic pairs exercise evidence-sensitive action
  selection across schema/authorization, recovery/upstream, temporal order,
  dependency topology, contradiction and source availability. The Block A.1
  suite also tests multi-step revision and unavailable-source recovery through
  the actual controller and Gateway.
- Unsupported evidence references are rejected at the controller boundary,
  including references in hypothesis revisions and action rationale text.
- Mock HTTP transport exercises the structured provider through the controller;
  offline mode is verified to make no provider request.
- Existing scheduler prerequisite diagnosis is replay-verified and conservative.
- Existing visible synthetic v1 results remain preserved.
- No Level 2 remediation operation was added.

## Open readiness gaps

- Genuine external model execution and provider-specific schema compatibility.
- Broader prompt-injection resistance, calibrated confidence, a large blind
  evaluation and live GCP integration.
- Causal coverage beyond the four supported originating mechanisms.
- A larger, independently authored and properly held-out evaluation set.

## Block B and C

The unified application runs the catalog, CLI, local HTTP telemetry demo
and synchronous API through the same investigation function. It supports
separate verified root and proximate claims, report persistence and JSON
export. See [evaluation](evaluation.md) for the 24-case regression set and
18 additional visible scenarios. Local examination still leaves external
provider behavior and organizer cases unverified.
