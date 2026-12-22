"""Provider registry: built-in drivers + catalog-driven generic driver."""

from __future__ import annotations

from core.llm_providers.base import LLMError, LLMProvider, classify_status
from core.llm_providers.deepseek_provider import DeepSeekProvider
from core.llm_providers.mistral_provider import MistralProvider
from core.llm_providers.openai_compatible import OpenAICompatibleProvider
from core.llm_providers.openrouter_provider import OpenRouterProvider
from core.llm_providers.qwen_provider import QwenProvider

PROVIDERS: dict[str, type[OpenAICompatibleProvider]] = {
    cls.id: cls for cls in (MistralProvider, QwenProvider, DeepSeekProvider, OpenRouterProvider)
}

__all__ = [
    "PROVIDERS", "DeepSeekProvider", "LLMError", "LLMProvider", "MistralProvider",
    "OpenAICompatibleProvider", "OpenRouterProvider", "QwenProvider",
    "classify_status", "make_provider",
]


def make_provider(provider_id: str, api_key: str, model: str | None = None) -> LLMProvider:
    cls = PROVIDERS.get(provider_id)
    if cls is None:
        raise KeyError(f"unknown provider: {provider_id}")
    return cls(api_key, model=model)
