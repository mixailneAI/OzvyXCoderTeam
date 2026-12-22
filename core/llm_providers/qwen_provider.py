"""Qwen via DashScope OpenAI-compatible endpoint (international)."""

from __future__ import annotations

from core.llm_providers.openai_compatible import OpenAICompatibleProvider


class QwenProvider(OpenAICompatibleProvider):
    id = "qwen"
    name = "Qwen (DashScope)"
    base_url = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    default_model = "qwen-plus"
