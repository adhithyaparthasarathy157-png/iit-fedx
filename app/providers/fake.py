"""Deterministic provider used by foundation tests; it never makes network calls."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.providers.base import (
    OutputModel,
    ProviderError,
    ProviderResponse,
    ProviderUsage,
    StructuredOutputRequest,
)


class DeterministicFakeProvider:
    def __init__(self, responses: dict[str, dict[str, Any]], model_id: str = "foundation-fake"):
        self._responses = responses
        self._model_id = model_id
        self.requests: list[StructuredOutputRequest] = []

    @property
    def model_id(self) -> str:
        return self._model_id

    async def generate_structured(
        self,
        request: StructuredOutputRequest,
        output_model: type[OutputModel],
    ) -> ProviderResponse[OutputModel]:
        self.requests.append(request)
        payload = self._responses.get(output_model.__name__)
        if payload is None:
            raise ProviderError(f"fake response missing for {output_model.__name__}")
        try:
            output: BaseModel = output_model.model_validate(payload)
        except ValueError:
            raise ProviderError("invalid structured response") from None
        return ProviderResponse(
            output=output,
            model_id=self.model_id,
            usage=ProviderUsage(input_tokens=0, output_tokens=0, measurement="estimated"),
        )
