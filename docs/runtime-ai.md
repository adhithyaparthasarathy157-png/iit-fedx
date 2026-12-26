# Block A runtime AI integration

## Runtime path and modes

`investigate()` owns the controller loop. It builds a bounded context from the
current assessment, evidence, active hypotheses, previous reads, reconstructed
timeline, observed dependency edges, budget and eligible Gateway requests. In
`ai_assisted` mode it resolves the configured provider; in `simulated_ai` mode
it uses a deterministic local policy. In `offline_deterministic` mode it makes
no provider call. All three modes then persist the plan/checkpoint and use the
same Gateway for reads.

The model receives no tool executor. It can suggest hypotheses and rank stable
IDs that the application generated. The controller rejects IDs outside the
current candidate set, invalid evidence references, unregistered operations
and unauthorized resource names. A hypothesis without deterministic support
remains untested. The provider cannot create evidence, modify permissions,
change budgets, or declare causal verification.

Run the local demonstration:

```powershell
uv --cache-dir .uv-cache run --locked python -m app.demo_block_a
```

Run with no provider or key:

```text
INCIDENT_INTELLIGENCE_REASONING_MODE=offline_deterministic
```

Exercise the provider path without a key:

```text
INCIDENT_INTELLIGENCE_REASONING_MODE=simulated_ai
```

For genuine provider use, configure the values in the process environment,
not in a committed `.env` file:

```text
INCIDENT_INTELLIGENCE_REASONING_MODE=ai_assisted
INCIDENT_INTELLIGENCE_MODEL_PROVIDER=openai_compatible
INCIDENT_INTELLIGENCE_MODEL_IDENTIFIER=<provider-supported-model-id>
INCIDENT_INTELLIGENCE_MODEL_API_KEY=<secret-from-secret-manager>
INCIDENT_INTELLIGENCE_MODEL_RESPONSE_MODE=json_schema
```

For Google Gemini, use its
[OpenAI-compatible endpoint](https://ai.google.dev/gemini-api/docs/openai) and a
compatible model ID such as `gemini-3.5-flash-lite`. Local development can keep
these settings in the root `.env` file, which the backend loads and Git ignores.
Keep the real key out of `.env.example` and source control.

`json_schema` requests strict Structured Outputs; set `json_object` only for a
compatible provider/model that cannot use the schema mode. Both paths validate
the response locally with Pydantic. JSON mode guarantees JSON syntax only.
The provider request schema omits array/string bounds and format hints that are
revalidated locally after decoding, keeping nested schemas within provider
compilation limits.
The provider is OpenAI-compatible Chat Completions at the configured HTTPS
base URL. Loopback HTTP is accepted for local mock servers only. No provider
key or real model was used during this work.

## Context, action choice and persistence

Context selection is deterministic, preserves evidence identifiers, sanitizes
signal/assessment/hypothesis fields, redacts evidence summaries, labels
retrieved evidence untrusted, and records IDs omitted by the size cap. Evidence
supporting or contradicting a current candidate is preserved; if protected
context cannot fit, the call fails closed. Timeline and dependency evidence
IDs are attached to eligible actions when resource identity matches. Raw
observed dependency edges are presented as observations, not causal proof. A
candidate that tests dependency metadata can inspect any resource already in
trusted authorization scope. The planner validates stored observations and
does not grant new resource access.

The baseline planner ranks selective checks and disputed mechanisms. Valid
provider ranks reorder only generated actions. It never supplies tool
parameters. Tool-call authorization, schema validation, budgets, deduplication
and persistence remain in the Gateway/controller. Selection summaries,
action IDs, evidence IDs, provider/model identity, status, attempt count and
usage measurement are in checkpoint records; raw prompts and chain-of-thought
are not persisted.

Provider responses are revalidated at the controller boundary, including
responses already represented by the typed response model. Evidence IDs in
proposal/revision fields and evidence-citation text must refer to retrieved
context; omitted, fabricated, foreign-investigation and failed-call references
are rejected as invalid model output. Revisions may attach a retrieved
observation as contextual evidence without treating it as causal support.
Accepted revision status and evidence associations are copied into the
reasoning trace. An invalid response follows the configured bounded fallback
policy and does not update trusted hypothesis state.

The local simulated provider is a deterministic policy over available context.
It can propose an untested mechanism and prioritize action context, but it is
not a language model and its results must not be presented as model accuracy.

## Limits, errors and recovery

`INVESTIGATION_MAX_MODEL_CALLS`, `INVESTIGATION_MAX_TOKEN_USAGE`,
`MODEL_MAX_INPUT_CHARS`, `MODEL_MAX_OUTPUT_TOKENS`, request timeout and retry
limit are enforced. A call reserves a conservative prompt/output estimate
before dispatch. If the provider reports usage, those token counts replace the
reservation; when usage is unavailable, an estimate is retained. Failed calls
consume the reservation and each retry is counted. A pending model checkpoint
is persisted before dispatch; a restart does not replay an uncertain provider
request. This avoids duplicate paid requests but may leave an outcome unknown.

`REASONING_FALLBACK=stop` is the default: missing configuration or provider
failure ends the investigation with an explicit reason. Set
`REASONING_FALLBACK=deterministic` to continue using the deterministic plan;
the failed model event and fallback flag remain visible. Provider response
bodies and credentials are excluded from errors and logs.

The token estimate is a bounded approximation, not tokenizer-exact accounting.
Provider-reported usage is exact only for the response reported by that
provider; failed HTTP attempts may not expose billable usage. Context redaction
uses the repository's existing patterns and is not general DLP. Mocked prompt
injection tests cannot establish live model resistance.

## Verification evidence

`tests/test_runtime_reasoning.py` and `tests/test_block_a1.py` exercise the
provider through `investigate()`, typed responses, Gateway reads, checkpoint
usage, evidence rejection, contradiction-aware revision, and recovery after
unavailable, empty, timed-out and failed reads. The Block A.1 suite has six
distinct paired behavior categories. Temporal-order, contradiction, and
source-availability cases include multi-step reads and replanning; separate
tests cover recovery and upstream failure, plus shared/independent dependency
selection. The evidence-driven provider in these tests is a context-only
deterministic test double, not a genuine model. The A37 test uses mock HTTP
transport through the integrated controller and verifies offline mode stays
offline. Existing v1 benchmark scores remain separately recorded and were not
changed. Two synthetic no-evidence smoke runs completed through the service and
HTTP API with Gemini 3.5 Flash-Lite, one model call each. They reported 846 input
plus 78 output tokens, and 926 input plus 84 output tokens. Both reports stayed
inconclusive, as expected. This confirms provider connectivity, structured
parsing, and usage accounting; it does not establish diagnostic accuracy or
performance on real incidents. A separate schema-case live response proposed an
out-of-scope hypothesis; the controller rejected it and stopped without
applying the model proposal. Billing tier and charges depend on the Google
project.

Generalized causal verification and larger independent/hidden evaluation
remain future work. See [requirements traceability](requirements-traceability.md)
and [Level 1 readiness](level1-readiness.md).
