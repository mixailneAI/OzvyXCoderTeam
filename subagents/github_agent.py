"""GitHubAgent: proposes GitHub operations; never handles credentials."""

from prompts.github_agent import SYSTEM_PROMPT
from subagents.base import SubAgent


class GitHubAgent(SubAgent):
    name = "github"
    system_prompt = SYSTEM_PROMPT
