from __future__ import annotations

import asyncio

import pytest
from pydantic import BaseModel

from app.providers.base import ProviderError, StructuredOutputRequest
from app.providers.fake import DeterministicFakeProvider


class Classification(BaseModel):
    label: str


def test_fake_provider_returns_validated_deterministic_output() -> None:
    provider = DeterministicFakeProvider({"Classification": {"label": "inconclusive"}})
    request = StructuredOutputRequest(
        system_instruction="Return only the requested structured output.",
        user_prompt="Classify this synthetic example.",
        seed=7,
    )

    response = asyncio.run(provider.generate_structured(request, Classification))

    assert response.output.label == "inconclusive"
    assert response.model_id == "foundation-fake"
    assert response.usage.input_tokens == response.usage.output_tokens == 0
    assert provider.requests == [request]


def test_fake_provider_rejects_undeclared_response_model() -> None:
    provider = DeterministicFakeProvider({})
    request = StructuredOutputRequest(
        system_instruction="Use JSON.", user_prompt="Synthetic input."
    )

    with pytest.raises(ProviderError):
        asyncio.run(provider.generate_structured(request, Classification))


def test_invalid_provider_payload_is_private():
    provider = DeterministicFakeProvider({"Classification": {"unexpected": "hidden"}})
    request = StructuredOutputRequest(system_instruction="JSON", user_prompt="test")
    assert request.seed is None
    with pytest.raises(ProviderError) as caught:
        asyncio.run(provider.generate_structured(request, Classification))
    assert "hidden" not in str(caught.value)
