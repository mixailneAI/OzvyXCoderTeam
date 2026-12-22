"""Skill builder: enforces the size contract every skill must satisfy."""

from __future__ import annotations

import re

from core.skills.base import Skill

MIN_LINES = 50
MIN_WORDS = 200

_STOP = frozenset("""
and or but if then than that which while because so nor yet although unless
a an the of to in on at by with from as into onto per via for
is are was were be been being it its this these those there here
""".split())

_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def meaningful_words(text: str) -> list[str]:
    """Words without punctuation, conjunctions, articles and prepositions."""
    return [w for w in _WORD.findall(text) if w.lower() not in _STOP]


def build(*, name: str, description: str, role: str,
          principles: list[str], rules: list[str], contract: list[str],
          refuse: list[str], verify: list[str],
          tools: tuple[str, ...] = (), **flags: bool) -> Skill:
    sections = (
        ("Operating principles", principles),
        ("Concrete rules", rules),
        ("Output contract", contract),
        ("Refuse these", refuse),
        ("Verify before finishing", verify),
    )
    lines = [f"Role: {name}. {role}", ""]
    for title, items in sections:
        lines.append(f"{title}:")
        lines.extend(f"{index}. {item}" for index, item in enumerate(items, 1))
        lines.append("")
    prompt = "\n".join(lines).rstrip() + "\n"
    depth = len(prompt.splitlines())
    words = len(meaningful_words(prompt))
    assert depth >= MIN_LINES, f"{name}: {depth} lines, need {MIN_LINES}"
    assert words >= MIN_WORDS, f"{name}: {words} meaningful words, need {MIN_WORDS}"
    skill = Skill(name=name, description=description, system_prompt=prompt,
                  tools=list(tools), extra_flags=dict(flags))
    skill.validate()
    return skill
