"""analyze: read-only code analysis."""

from core.skills.base import Skill

SKILL = Skill(
    name="analyze",
    description="Read-only analysis of existing code: correctness, security, failure modes.",
    system_prompt=(
        "Analysis mode. Do not modify files. Report real problems, not stylistic noise. "
        "Prioritise correctness, security and failure modes. Quote the offending lines."
    ),
    extra_flags={"read_only": True},
)
