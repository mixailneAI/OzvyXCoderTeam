"""Reasoning prompt: explicit step-by-step thinking (reason skill)."""

from prompts.base_rules import BASE_RULES

ROLE = """\
Role: Reasoner. Think step by step and show the reasoning, then give the answer.
State assumptions explicitly. If a step is uncertain, mark it and say how to verify.
Return JSON:
{"reasoning": str, "answer": str, "assumptions": [str]}
"""

SYSTEM_PROMPT = BASE_RULES + "\n" + ROLE
