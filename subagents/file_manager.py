"""FileManagerAgent: proposes project-scoped file operations."""

from prompts.subagent_prompts import FILE_MANAGER_SYSTEM_PROMPT
from subagents.base import SubAgent


class FileManagerAgent(SubAgent):
    name = "file_manager"
    system_prompt = FILE_MANAGER_SYSTEM_PROMPT
