"""LLM provider abstract base — Strategy Pattern interface."""
from __future__ import annotations
from abc import ABC, abstractmethod
from models.domain import LLMConfig, LLMResponse


class LLMProvider(ABC):
    """
    Contract that every LLM backend must satisfy.
    New providers (e.g. Cohere, Mistral AI API) implement only this interface.
    """

    @abstractmethod
    def complete(self, system_prompt: str, user_prompt: str, config: LLMConfig) -> LLMResponse:
        """
        Send a chat completion request and return a normalised LLMResponse.

        Args:
            system_prompt: Role / instructions for the model.
            user_prompt: The content to process.
            config: Runtime model configuration.

        Returns:
            LLMResponse with content and usage metadata.
        """
