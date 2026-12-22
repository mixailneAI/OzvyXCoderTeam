"""Dataclasses for models.dev catalog entries (defensive parsing)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelInfo:
    id: str
    name: str
    context: int = 0
    output: int = 0
    tool_call: bool = False
    reasoning: bool = False
    cost_input: float = 0.0
    cost_output: float = 0.0

    @classmethod
    def from_raw(cls, raw: dict) -> ModelInfo:
        limit = raw.get("limit") or {}
        cost = raw.get("cost") or {}
        return cls(
            id=str(raw.get("id", "")),
            name=str(raw.get("name") or raw.get("id") or ""),
            context=int(limit.get("context") or 0),
            output=int(limit.get("output") or 0),
            tool_call=bool(raw.get("tool_call", False)),
            reasoning=bool(raw.get("reasoning", False)),
            cost_input=float(cost.get("input") or 0.0),
            cost_output=float(cost.get("output") or 0.0),
        )


@dataclass(frozen=True)
class ProviderInfo:
    id: str
    name: str
    api: str = ""
    env: list[str] = field(default_factory=list)
    models: dict[str, ModelInfo] = field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict) -> ProviderInfo:
        models: dict[str, ModelInfo] = {}
        for key, value in (raw.get("models") or {}).items():
            if isinstance(value, dict):
                info = ModelInfo.from_raw({"id": key, **value})
                models[info.id] = info
        return cls(
            id=str(raw.get("id", "")),
            name=str(raw.get("name") or raw.get("id") or ""),
            api=str(raw.get("api") or ""),
            env=[str(item) for item in (raw.get("env") or [])],
            models=models,
        )
