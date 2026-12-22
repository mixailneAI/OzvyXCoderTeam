"""DeepSeek (https://api.deepseek.com/v1)."""

from __future__ import annotations

from core.llm_providers.openai_compatible import OpenAICompatibleProvider


class DeepSeekProvider(OpenAICompatibleProvider):
    id = "deepseek"
    name = "DeepSeek"
    base_url = "https://api.deepseek.com/v1"
    default_model = "deepseek-chat"
