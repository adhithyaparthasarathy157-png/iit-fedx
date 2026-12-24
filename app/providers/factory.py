"""Create only the explicitly configured investigation reasoning strategy."""

from app.config import Settings
from app.providers.base import LLMProvider, ProviderError
from app.providers.openai_compatible import configured_provider
from app.providers.simulated import SimulatedReasoningProvider


def configured_reasoner(settings: Settings) -> LLMProvider | None:
    if settings.reasoning_mode == "offline_deterministic":
        return None
    if settings.reasoning_mode == "simulated_ai":
        return SimulatedReasoningProvider()
    provider = configured_provider(settings)
    if provider is None:
        raise ProviderError("AI-assisted mode requires a configured provider", code="misconfigured")
    return provider
