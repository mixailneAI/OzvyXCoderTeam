"""OpenRouter (https://openrouter.ai/api/v1) — aggregator, model 'openrouter/auto'."""

from __future__ import annotations

from core.llm_providers.openai_compatible import OpenAICompatibleProvider


class OpenRouterProvider(OpenAICompatibleProvider):
    id = "openrouter"
    name = "OpenRouter"
    base_url = "https://openrouter.ai/api/v1"
    default_model = "openrouter/auto"
