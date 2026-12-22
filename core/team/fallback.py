"""Fallback chain with retry: temporary errors are retried before switching.

Permanent errors (401/402/403/4xx) switch silently. Temporary (429/5xx/network)
are retried with backoff, then the user is asked (confirm mode) or we switch.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from core.llm_providers.base import LLMError, LLMProvider

log = logging.getLogger(__name__)

Factory = Callable[[str], "LLMProvider | None"]
Ask = Callable[[str], bool]
Notify = Callable[[str], None]

RETRY_DELAYS = (12.0, 35.0)


def build_order(leader: str, fallback_order: list[str], configured: list[str]) -> list[str]:
    """Leader first, then explicit fallback order, then the rest; deduplicated."""
    order: list[str] = []
    for pid in [leader, *fallback_order, *configured]:
        if pid and pid not in order:
            order.append(pid)
    return order


class FallbackManager:
    def __init__(self, order: list[str], factory: Factory, ask: Ask | None = None,
                 notify: Notify | None = None, delays: tuple[float, ...] = RETRY_DELAYS) -> None:
        self.order = order
        self.factory = factory
        self.ask = ask
        self.notify = notify
        self.delays = delays
        self._failed: set[str] = set()

    def _say(self, message: str) -> None:
        if self.notify is not None:
            self.notify(message)

    def _attempt(self, provider: LLMProvider, pid: str,
                 messages: list[dict[str, str]], options: dict) -> str:
        """One provider: retry temporary failures with backoff, then give up."""
        for index in range(len(self.delays) + 1):
            try:
                return provider.chat(messages, **options)
            except LLMError as exc:
                if exc.kind != "temporary" or index >= len(self.delays):
                    raise
                delay = self.delays[index]
                self._say(f"{pid}: {exc.kind} error, retry in {delay:.0f}s "
                          f"({index + 1}/{len(self.delays)})")
                time.sleep(delay)
        raise LLMError(f"{pid}: retries exhausted")

    def call(self, messages: list[dict[str, str]], **options: object) -> tuple[str, str]:
        """Try providers in order. Returns (provider_id, text). LLMError when all fail."""
        errors: list[str] = []
        for pid in self.order:
            if pid in self._failed:
                continue
            provider = self.factory(pid)
            if provider is None:
                continue
            try:
                return pid, self._attempt(provider, pid, messages, options)
            except LLMError as exc:
                errors.append(f"{pid}: {exc}")
                self._failed.add(pid)
                if exc.kind == "temporary" and self.ask is not None:
                    if not self.ask(f"{pid} is unavailable ({exc}). Switch to next? [y/n]"):
                        raise LLMError(f"fallback declined by user; last error: {exc}") from exc
                log.warning("provider %s failed (%s): %s", pid, exc.kind, exc)
        detail = "; ".join(errors) if errors else "no providers available"
        raise LLMError(f"all providers failed: {detail}")


class FallbackProvider(LLMProvider):
    """Provider facade: every chat goes through the fallback chain."""

    id = "fallback"
    name = "Fallback chain"

    def __init__(self, manager: FallbackManager) -> None:
        super().__init__("unused-by-fallback")
        self.manager = manager
        self.last_provider = ""

    def chat(self, messages: list[dict[str, str]], **options: object) -> str:
        pid, text = self.manager.call(messages, **options)
        self.last_provider = pid
        return text
