"""Agent registry: class map, per-session instance cache, lead provider selection."""

from __future__ import annotations

from core import config as cfgmod
from core.llm_providers.base import LLMProvider
from core.skills import modes
from core.skills.base import Skill
from subagents.base import SubAgent
from subagents.coder import CoderAgent
from subagents.file_manager import FileManagerAgent
from subagents.fixer import FixerAgent
from subagents.github_agent import GitHubAgent
from subagents.researcher import ResearcherAgent
from subagents.reviewer import ReviewerAgent
from subagents.switcher import SwitcherAgent
from subagents.tester import TesterAgent

AGENTS: dict[str, type[SubAgent]] = {
    cls.name: cls
    for cls in (CoderAgent, TesterAgent, FixerAgent, ResearcherAgent,
                FileManagerAgent, GitHubAgent, ReviewerAgent, SwitcherAgent)
}


class AgentRegistry:
    """One provider per session; agents are created lazily and cached."""

    def __init__(self, provider: LLMProvider, skills: list[Skill] | None = None) -> None:
        self.provider = provider
        self.skills = list(skills or [])
        self._cache: dict[str, SubAgent] = {}

    def get(self, name: str) -> SubAgent:
        cls = AGENTS.get(name)
        if cls is None:
            raise KeyError(f"unknown agent: {name}")
        if name not in self._cache:
            agent = cls(self.provider)
            if self.skills:
                agent.system_prompt = modes.apply(agent.system_prompt, self.skills)
            self._cache[name] = agent
        return self._cache[name]

    def names(self) -> list[str]:
        return sorted(AGENTS)


def get_lead() -> str:
    """Lead provider id (empty when none configured)."""
    return cfgmod.load_config().provider


def set_lead(provider_id: str) -> None:
    cfg = cfgmod.load_config()
    cfg.provider = provider_id
    cfgmod.save_config(cfg)
