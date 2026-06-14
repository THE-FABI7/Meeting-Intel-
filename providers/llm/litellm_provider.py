"""
LiteLLM-backed LLM provider.

LiteLLM normalises calls to OpenAI, Anthropic, Gemini, Groq, Ollama and 100+
other providers under a single interface, making it trivial to add new backends.
"""
from __future__ import annotations
import time
from typing import Any
from models.domain import LLMConfig, LLMResponse, ModelProvider
from providers.llm.base import LLMProvider
from utils.logging_config import get_logger

log = get_logger(__name__)


class LiteLLMProvider(LLMProvider):
    """
    Concrete LLM provider that delegates all calls to the litellm library.
    This class owns the translation between our domain model and litellm's API.
    """

    def complete(self, system_prompt: str, user_prompt: str, config: LLMConfig) -> LLMResponse:
        try:
            import litellm
        except ImportError:
            raise RuntimeError("litellm is not installed. Run: pip install litellm")

        # Build kwargs dynamically — only pass what's needed per provider
        kwargs: dict[str, Any] = {
            "model": config.model_id,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
        }

        # Inject API keys at call time — never stored globally
        if config.provider == ModelProvider.OPENAI and config.api_key:
            kwargs["api_key"] = config.api_key
        elif config.provider == ModelProvider.ANTHROPIC and config.api_key:
            kwargs["api_key"] = config.api_key
        elif config.provider == ModelProvider.GEMINI and config.api_key:
            kwargs["api_key"] = config.api_key
        elif config.provider == ModelProvider.GROQ and config.api_key:
            kwargs["api_key"] = config.api_key
        elif config.provider == ModelProvider.OLLAMA and config.base_url:
            kwargs["api_base"] = config.base_url

        log.info("llm_request_start", model=config.model_id, provider=config.provider)
        t0 = time.perf_counter()

        response = litellm.completion(**kwargs)

        latency = round(time.perf_counter() - t0, 3)
        usage = response.usage or {}
        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
        completion_tokens = getattr(usage, "completion_tokens", 0) or 0

        log.info(
            "llm_request_complete",
            model=config.model_id,
            latency_s=latency,
            tokens_total=prompt_tokens + completion_tokens,
        )

        return LLMResponse(
            content=response.choices[0].message.content or "",
            model_used=response.model or config.model_id,
            tokens_prompt=prompt_tokens,
            tokens_completion=completion_tokens,
            tokens_total=prompt_tokens + completion_tokens,
            latency_seconds=latency,
        )
