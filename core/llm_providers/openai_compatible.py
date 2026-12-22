"""OpenAI-compatible /chat/completions driver (requests only, no SDK)."""

from __future__ import annotations

import requests

from core.llm_providers.base import LLMError, LLMProvider, classify_status


class OpenAICompatibleProvider(LLMProvider):
    base_url: str = ""

    def chat(self, messages: list[dict[str, str]], **options: object) -> str:
        url = self.base_url.rstrip("/") + "/chat/completions"
        # Only pass known-safe optional fields; never leak unknown kwargs that
        # some providers reject with HTTP 400.
        allowed = {}
        for key in ("temperature", "max_tokens", "top_p", "stop"):
            if key in options:
                allowed[key] = options[key]
        payload: dict[str, object] = {
            "model": self.model,
            "messages": messages,
            **allowed,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise LLMError(f"{self.id}: network error: {exc}", kind="temporary") from exc
        if response.status_code != 200:
            body = (response.text or "").replace(self.api_key, "***").strip()
            if len(body) > 400:
                body = body[:400] + "…"
            if not body:
                body = response.reason or "(empty body)"
            hint = ""
            lowered = body.lower()
            if response.status_code in (401, 403):
                hint = " — проверь API-ключ (/key mistral <ключ>)"
            elif response.status_code == 400:
                hint = (f" — модель {self.model!r} или формат запроса; "
                        f"смени: /providers use {self.id} mistral-small-latest")
            elif response.status_code in (401, 403) and (
                "tier" in lowered or "subscription" in lowered
            ):
                hint = (f" — model '{self.model}' may be unavailable on your plan;"
                        f" see /providers models {self.id}")
            raise LLMError(
                f"{self.id}: HTTP {response.status_code}: {body}{hint}",
                status=response.status_code,
                kind=classify_status(response.status_code),
            )
        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"{self.id}: malformed response: {exc}", kind="temporary") from exc
        if not isinstance(content, str):
            raise LLMError(f"{self.id}: non-text content in response", kind="temporary")
        return content

    @classmethod
    def for_catalog(cls, pid: str, name: str, api: str, api_key: str,
                    model: str) -> "OpenAICompatibleProvider":
        """Build a one-off OpenAI-compatible provider from catalog metadata."""
        instance = cls(api_key, model=model)
        instance.id = pid
        instance.base_url = api
        return instance


