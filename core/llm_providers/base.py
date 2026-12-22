"""LLM provider contract + error taxonomy for fallback decisions."""

from __future__ import annotations

from abc import ABC, abstractmethod


class LLMError(Exception):
    """Provider failure. kind: 'permanent' (switch silently) or 'temporary' (ask)."""

    def __init__(self, message: str, *, status: int | None = None,
                 kind: str = "temporary") -> None:
        super().__init__(message)
        self.status = status
        self.kind = kind


def classify_status(status: int) -> str:
    """429 and 5xx are temporary; other 4xx (401/402/403/404...) are permanent."""
    if status == 429 or status >= 500:
        return "temporary"
    return "permanent"


class LLMProvider(ABC):
    id: str = ""
    name: str = ""
    default_model: str = ""
    preferred_models: tuple[str, ...] = ()

    def __init__(self, api_key: str, model: str | None = None, timeout: float = 60.0) -> None:
        if not api_key:
            raise ValueError(f"{self.id or type(self).__name__}: empty API key")
        self.api_key = api_key
        self.model = model or self.default_model
        self.timeout = timeout

    @abstractmethod
    def chat(self, messages: list[dict[str, str]], **options: object) -> str:
        """One completion. messages: [{"role": ..., "content": ...}]. Returns text."""
