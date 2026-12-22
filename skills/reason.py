"""reason: explicit step-by-step reasoning."""

from core.skills.base import Skill

SKILL = Skill(
    name="reason",
    description="Show step-by-step reasoning and state assumptions.",
    system_prompt=(
        "Reasoning mode. Think step by step and show the reasoning in the output. "
        "State every assumption. Mark uncertain steps and say how to verify them."
    ),
    extra_flags={"show_reasoning": True},
)
