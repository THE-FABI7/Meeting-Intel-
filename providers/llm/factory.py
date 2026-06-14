"""LLM provider factory — returns the correct LLMProvider for a given config."""
from __future__ import annotations
from models.domain import LLMConfig, ModelProvider
from providers.llm.base import LLMProvider
from providers.llm.litellm_provider import LiteLLMProvider

# All cloud and local providers currently route through LiteLLM.
# A future custom provider (e.g. a private Azure deployment wrapper)
# would be added here without touching any other module.
_PROVIDER_MAP: dict[ModelProvider, type[LLMProvider]] = {
    ModelProvider.OPENAI: LiteLLMProvider,
    ModelProvider.ANTHROPIC: LiteLLMProvider,
    ModelProvider.GEMINI: LiteLLMProvider,
    ModelProvider.GROQ: LiteLLMProvider,
    ModelProvider.OLLAMA: LiteLLMProvider,
}


def get_llm_provider(config: LLMConfig) -> LLMProvider:
    """
    Resolve and instantiate the appropriate LLM provider.

    Raises:
        ValueError: If the provider is not registered.
    """
    provider_class = _PROVIDER_MAP.get(config.provider)
    if not provider_class:
        raise ValueError(f"No LLM provider registered for '{config.provider}'")
    return provider_class()
