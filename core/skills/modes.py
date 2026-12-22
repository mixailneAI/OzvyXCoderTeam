"""Compose skill prompts onto an agent prompt and merge their flags."""

from __future__ import annotations

from collections.abc import Iterable

from core.skills.base import Skill


def apply(prompt: str, skills: Iterable[Skill]) -> str:
    """Append each skill prompt in order; empty skills leave the prompt untouched."""
    parts = [prompt]
    for skill in skills:
        parts.append(f"Skill: {skill.name}\n{skill.system_prompt}")
    return "\n\n".join(parts)


def flags(skills: Iterable[Skill]) -> dict[str, bool]:
    """Later skills win on conflicting flags."""
    merged: dict[str, bool] = {}
    for skill in skills:
        merged.update(skill.extra_flags)
    return merged


def tools(skills: Iterable[Skill]) -> list[str]:
    seen: list[str] = []
    for skill in skills:
        for tool in skill.tools:
            if tool not in seen:
                seen.append(tool)
    return seen
