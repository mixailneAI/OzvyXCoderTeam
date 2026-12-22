"""agent_switch: hand work between agents explicitly."""

from core.skills.base import Skill

SKILL = Skill(
    name="agent_switch",
    description="Delegate explicitly between coder, tester, fixer, reviewer and github.",
    system_prompt=(
        "Delegation mode. Never do another agent's work yourself. "
        "Hand over a concrete task with the context needed to finish it. "
        "Available agents: coder, tester, fixer, researcher, file_manager, github, reviewer."
    ),
    extra_flags={"allow_switch": True},
)
