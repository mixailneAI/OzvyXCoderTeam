"""ReviewerAgent: mandatory SHIP / FIX FIRST / DO NOT SHIP verdict."""

from prompts.reviewer import SYSTEM_PROMPT
from subagents.base import SubAgent


class ReviewerAgent(SubAgent):
    name = "reviewer"
    system_prompt = SYSTEM_PROMPT
