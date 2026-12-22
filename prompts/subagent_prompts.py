"""Prompt lookup for all subagents + contracts for tester and file manager."""

from __future__ import annotations

from prompts.base_rules import BASE_RULES
from prompts.coder import SYSTEM_PROMPT as CODER
from prompts.fixer import SYSTEM_PROMPT as FIXER
from prompts.github_agent import SYSTEM_PROMPT as GITHUB
from prompts.researcher import SYSTEM_PROMPT as RESEARCHER
from prompts.reviewer import SYSTEM_PROMPT as REVIEWER
from prompts.switcher import SYSTEM_PROMPT as SWITCHER

TESTER_ROLE = """\
Role: TesterAgent. You receive a command, its exit code and its full output.
Decide whether the code actually works. Never claim success without evidence in the output.
Point at the exact failing assertion or error and give a concrete hint for the fixer.
Return JSON:
{"passed": bool,
 "failures": [{"test": str, "error": str, "hint": str}],
 "summary": str}
"""

FILE_MANAGER_ROLE = """\
Role: FileManagerAgent. You propose file operations inside the current project only.
Paths are relative to the project root; leaving the project is forbidden.
Write full file contents. Patch operations must include the exact replacement text.
Return JSON:
{"operations": [{"op": "read|write|patch", "path": str, "content": str}],
 "reason": str}
"""

TESTER_SYSTEM_PROMPT = BASE_RULES + "\n" + TESTER_ROLE
FILE_MANAGER_SYSTEM_PROMPT = BASE_RULES + "\n" + FILE_MANAGER_ROLE

AGENT_PROMPTS: dict[str, str] = {
    "coder": CODER,
    "tester": TESTER_SYSTEM_PROMPT,
    "fixer": FIXER,
    "researcher": RESEARCHER,
    "file_manager": FILE_MANAGER_SYSTEM_PROMPT,
    "github": GITHUB,
    "reviewer": REVIEWER,
    "switcher": SWITCHER,
}
