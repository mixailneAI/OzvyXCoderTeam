"""FixerAgent: repairs code from failure output."""

from prompts.fixer import SYSTEM_PROMPT
from subagents.base import SubAgent


class FixerAgent(SubAgent):
    name = "fixer"
    system_prompt = SYSTEM_PROMPT
