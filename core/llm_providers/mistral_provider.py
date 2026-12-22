"""Mistral AI (https://api.mistral.ai/v1). Codestral is available on the free tier."""

from __future__ import annotations

from core.llm_providers.openai_compatible import OpenAICompatibleProvider


class MistralProvider(OpenAICompatibleProvider):
    id = "mistral"
    name = "Mistral AI"
    base_url = "https://api.mistral.ai/v1"
    default_model = "mistral-small-latest"
    preferred_models = ("mistral-small-latest", "codestral-latest", "mistral-large-latest")
