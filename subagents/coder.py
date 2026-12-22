"""CoderAgent: writes complete code files."""

from prompts.coder import SYSTEM_PROMPT
from subagents.base import SubAgent


class CoderAgent(SubAgent):
    name = "coder"
    system_prompt = SYSTEM_PROMPT
