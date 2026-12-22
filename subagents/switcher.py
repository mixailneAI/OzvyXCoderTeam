"""SwitcherAgent: picks the next agent and hands it a precise task."""

from prompts.switcher import SYSTEM_PROMPT
from subagents.base import SubAgent


class SwitcherAgent(SubAgent):
    name = "switcher"
    system_prompt = SYSTEM_PROMPT
