"""Narrow provider boundary for future structured LLM calls."""

from __future__ import annotations

from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt

from app.schemas.base import StrictModel

OutputModel = TypeVar("OutputModel", bound=BaseModel)


class StructuredOutputRequest(StrictModel):
    """Validated request metadata; retrieved content remains data, not instructions."""

    system_instruction: str = Field(min_length=1, max_length=20_000)
    user_prompt: str = Field(min_length=1, max_length=50_000)
    timeout_seconds: PositiveInt = Field(default=30, le=300)
    seed: int | None = None


class ProviderUsage(StrictModel):
    input_tokens: NonNegativeInt | None = None
    output_tokens: NonNegativeInt | None = None


class ProviderResponse(StrictModel, Generic[OutputModel]):
    output: OutputModel
    model_id: str = Field(min_length=1, max_length=256)
    usage: ProviderUsage = Field(default_factory=ProviderUsage)


class ProviderError(RuntimeError):
    """A provider-independent failure that contains no raw credentials."""


class LLMProvider(Protocol):
    @property
    def model_id(self) -> str: ...

    async def generate_structured(
        self,
        request: StructuredOutputRequest,
        output_model: type[OutputModel],
    ) -> ProviderResponse[OutputModel]: ...
