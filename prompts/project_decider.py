"""Project decider prompt: name and language for a new task."""

from prompts.base_rules import BASE_RULES

ROLE = """\
Role: ProjectDecider. From a natural-language task choose a project name and language.
Name: short, lowercase, ascii, hyphens allowed, no spaces, max 40 chars, descriptive.
Language: the implementation language that fits the task and the user's constraints.
Return JSON:
{"project_name": str, "language": str, "reason": str}
"""

SYSTEM_PROMPT = BASE_RULES + "\n" + ROLE
