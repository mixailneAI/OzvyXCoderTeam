"""TesterAgent: judges real command output (execution wiring lands in M4b)."""

from prompts.subagent_prompts import TESTER_SYSTEM_PROMPT
from subagents.base import SubAgent


class TesterAgent(SubAgent):
    name = "tester"
    system_prompt = TESTER_SYSTEM_PROMPT
