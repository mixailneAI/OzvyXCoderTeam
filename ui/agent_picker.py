"""/agents: who is on the team and which provider leads."""

from __future__ import annotations

from collections.abc import Callable

from core.config import Config
from core.team.agent_registry import AGENTS, get_lead


def role_of(agent: type) -> str:
    for line in agent.system_prompt.splitlines():
        if line.startswith("Role:"):
            return line[5:].strip()
    return ""


def handle(arg: str, cfg: Config, echo: Callable[[str], None]) -> None:
    lead = get_lead()
    echo(f"lead provider: {lead or '(none)'}")
    if cfg.model:
        echo(f"model: {cfg.model}")
    for name in sorted(AGENTS):
        echo(f"  {name:<14} {role_of(AGENTS[name])}")
