"""Provider-independent structured-output interfaces and deterministic test doubles."""

from app.providers.base import LLMProvider, StructuredOutputRequest
from app.providers.fake import DeterministicFakeProvider
from app.providers.openai_compatible import OpenAICompatibleProvider, configured_provider

__all__ = [
    "DeterministicFakeProvider",
    "LLMProvider",
    "OpenAICompatibleProvider",
    "StructuredOutputRequest",
    "configured_provider",
]
