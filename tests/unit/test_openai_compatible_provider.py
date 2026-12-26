import asyncio

import pytest
from pydantic import Field, SecretStr

from app.config import Settings
from app.providers.base import ProviderError, StructuredOutputRequest
from app.providers.openai_compatible import (
    OpenAICompatibleProvider,
    _strict_schema,
    configured_provider,
)
from app.schemas.base import StrictModel


class Decision(StrictModel):
    label: str = Field(min_length=1)


class StubProvider(OpenAICompatibleProvider):
    def __init__(self, payload, **kwargs):
        super().__init__(
            model_id="test-model",
            base_url="https://provider.example/v1",
            api_key=SecretStr("synthetic-secret"),
            **kwargs,
        )
        self.payload = payload
        self.request_timeout = None

    def _post(self, body, timeout):
        self.request_timeout = timeout
        return self.payload


def response(content='{"label":"confirmed"}'):
    import json

    return json.dumps(
        {
            "model": "test-model-rev1",
            "choices": [{"message": {"content": content}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 5},
        }
    ).encode()


def test_provider_validates_structured_output_and_uses_actual_usage():
    provider = StubProvider(response())
    result = asyncio.run(
        provider.generate_structured(
            StructuredOutputRequest(system_instruction="Return JSON", user_prompt="Review"),
            Decision,
        )
    )
    assert result.output.label == "confirmed"
    assert result.model_id == "test-model-rev1"
    assert result.usage.input_tokens == 12
    assert result.usage.output_tokens == 5
    assert provider.request_timeout == 30


def test_provider_rejects_invalid_json_without_leaking_response():
    provider = StubProvider(response('{"unexpected":"private"}'))
    with pytest.raises(ProviderError) as caught:
        asyncio.run(
            provider.generate_structured(
                StructuredOutputRequest(system_instruction="Return JSON", user_prompt="Review"),
                Decision,
            )
        )
    assert "private" not in str(caught.value)


def test_provider_schema_drops_constraints_checked_by_pydantic_after_response():
    schema = _strict_schema(
        {
            "type": "object",
            "properties": {
                "ids": {
                    "type": "array",
                    "maxItems": 32,
                    "items": {"type": "string", "format": "uuid"},
                }
            },
            "required": ["ids"],
        }
    )

    assert "maxItems" not in schema["properties"]["ids"]
    assert "format" not in schema["properties"]["ids"]["items"]


def test_provider_rejects_non_loopback_http():
    with pytest.raises(ValueError):
        OpenAICompatibleProvider(
            model_id="test",
            base_url="http://provider.example/v1",
            api_key=SecretStr("synthetic-secret"),
        )


def test_provider_factory_requires_configured_credentials():
    settings = Settings(
        _env_file=None,
        model_provider="openai_compatible",
        model_identifier="current-configured-model",
    )
    with pytest.raises(ProviderError, match="credentials are not configured"):
        configured_provider(settings)
