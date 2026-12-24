# Model integration

The `OpenAICompatibleProvider` is an optional transport for Chat Completions
compatible endpoints. It accepts a trusted base URL, configured model ID,
environment-loaded `SecretStr` credential, bounded request timeout, retry count,
and output-token ceiling. HTTP is accepted only for loopback hosts. It sends no
tools or function definitions. Responses are size-limited and validated by the
requested Pydantic model. Token counts are returned only when the provider
reports them.

Default mode remains `offline_deterministic`; no credentials or network calls
are needed for tests or demonstrations. `ai_assisted` is configuration-ready,
but the provider is not yet connected to the investigation controller or
hypothesis engine. Do not interpret this transport as completed AI-assisted
diagnosis. Live provider compatibility and the current model identifier remain
unverified. Do not transmit real incident evidence until privacy and deployment
approval are established.

Set `INCIDENT_INTELLIGENCE_MODEL_PROVIDER=openai_compatible`, a current model
identifier, a trusted HTTPS base URL, and the API key in the process environment
to instantiate the provider through `configured_provider(Settings(...))`.
Never put the credential in `.env.example`, source control, logs, or reports.
