"""SubAgent base: system prompt injection, context passing, JSON reply parsing."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from core.llm_providers.base import LLMProvider

_FENCE = re.compile(
    r"```(?:json|JSON)?\s*\n?(.*?)\n?```",
    re.DOTALL,
)

_FILE_OBJ = re.compile(
    r'\{\s*"path"\s*:\s*"((?:\\.|[^"\\])*)"\s*,\s*"content"\s*:\s*"((?:\\.|[^"\\])*)"\s*\}',
    re.DOTALL,
)


def _unescape_json_str(s: str) -> str:
    try:
        return json.loads(f'"{s}"')
    except Exception:
        return (
            s.replace("\\n", "\n")
            .replace("\\t", "\t")
            .replace('\\"', '"')
            .replace("\\\\", "\\")
        )


def _as_coder_payload(value: dict) -> dict:
    if "files" in value or "smoke_tests" in value or "notes" in value:
        value.setdefault("files", [])
        value.setdefault("smoke_tests", [])
        return value
    if isinstance(value.get("path"), str) and isinstance(value.get("content"), str):
        return {
            "files": [{"path": value["path"], "content": value["content"]}],
            "smoke_tests": [],
            "notes": "single file object",
        }
    return value


def _salvage_files(text: str) -> dict:
    files = []
    for match in _FILE_OBJ.finditer(text):
        path = _unescape_json_str(match.group(1))
        content = _unescape_json_str(match.group(2))
        if path and content:
            files.append({"path": path, "content": content})
    if not files:
        return {}
    return {"files": files, "smoke_tests": [], "notes": "salvaged from truncated JSON"}


def parse_json_reply(text: str) -> dict:
    if not text or not text.strip():
        return {}
    candidates: list[str] = [text]
    for match in _FENCE.finditer(text):
        candidates.insert(0, match.group(1))
    decoder = json.JSONDecoder()
    for candidate in candidates:
        candidate = candidate.strip()
        if not candidate:
            continue
        try:
            value = json.loads(candidate)
            if isinstance(value, dict):
                return _as_coder_payload(value)
        except ValueError:
            pass
        index = candidate.find("{")
        while index != -1:
            try:
                value, _ = decoder.raw_decode(candidate[index:])
                if isinstance(value, dict):
                    normalized = _as_coder_payload(value)
                    if (
                        normalized.get("notes") == "single file object"
                        and len(normalized.get("files") or []) <= 1
                    ):
                        salvaged = _salvage_files(text)
                        if len(salvaged.get("files") or []) > 1:
                            return salvaged
                    return normalized
            except ValueError:
                pass
            index = candidate.find("{", index + 1)
    return _salvage_files(text)


@dataclass
class AgentResult:
    agent: str
    text: str
    data: dict = field(default_factory=dict)


class SubAgent:
    name: str = ""
    system_prompt: str = ""

    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider

    def run(self, task: str, context: dict | None = None) -> AgentResult:
        user = task
        if context:
            user += "\n\nContext:\n" + json.dumps(context, ensure_ascii=False, indent=2)
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user},
        ]
        text = self.provider.chat(messages, max_tokens=4096, temperature=0.2)
        return AgentResult(agent=self.name, text=text, data=parse_json_reply(text))


def make_agent(provider: LLMProvider, name: str, system_prompt: str) -> SubAgent:
    agent = SubAgent(provider)
    agent.name = name
    agent.system_prompt = system_prompt
    return agent
