"""Skill contract (spec 10.1)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Skill:
    name: str
    description: str
    system_prompt: str
    tools: list[str] = field(default_factory=list)
    extra_flags: dict[str, bool] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("skill name must be non-empty")
        if not isinstance(self.system_prompt, str) or not self.system_prompt.strip():
            raise ValueError(f"skill {self.name}: system_prompt must be non-empty")
        if not isinstance(self.tools, list) or not all(isinstance(x, str) for x in self.tools):
            raise ValueError(f"skill {self.name}: tools must be a list of strings")
        if not isinstance(self.extra_flags, dict) or not all(
            isinstance(k, str) and isinstance(v, bool) for k, v in self.extra_flags.items()
        ):
            raise ValueError(f"skill {self.name}: extra_flags must map str -> bool")

    @classmethod
    def from_dict(cls, raw: dict, name: str = "") -> Skill:
        skill = cls(
            name=str(raw.get("name") or name),
            description=str(raw.get("description") or ""),
            system_prompt=str(raw.get("system_prompt") or ""),
            tools=[str(x) for x in (raw.get("tools") or [])],
            extra_flags={str(k): bool(v) for k, v in (raw.get("extra_flags") or {}).items()},
        )
        skill.validate()
        return skill
