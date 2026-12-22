"""ResearcherAgent: facts with sources."""

from prompts.researcher import SYSTEM_PROMPT
from subagents.base import SubAgent


class ResearcherAgent(SubAgent):
    name = "researcher"
    system_prompt = SYSTEM_PROMPT
