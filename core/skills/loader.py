"""Load built-in skills from the skills package and user JSON skills."""

from __future__ import annotations

import importlib
import json
import logging
import pkgutil

from core.platform import get_config_dir
from core.skills.base import Skill

log = logging.getLogger(__name__)


def user_skills_dir():
    return get_config_dir() / "skills"


def builtin_skills() -> dict[str, Skill]:
    """Every skills/<name>.py exposing SKILL; broken modules are skipped, not fatal."""
    found: dict[str, Skill] = {}
    package = importlib.import_module("skills")
    for info in pkgutil.iter_modules(package.__path__):
        try:
            module = importlib.import_module(f"skills.{info.name}")
            skill = getattr(module, "SKILL", None)
            if isinstance(skill, Skill):
                skill.validate()
                found[skill.name] = skill
            for item in getattr(module, "SKILLS", []) or []:
                if isinstance(item, Skill):
                    item.validate()
                    found[item.name] = item
        except (ImportError, ValueError, AttributeError) as exc:
            log.warning("skill %s skipped: %s", info.name, exc)
    return found


def user_skills() -> dict[str, Skill]:
    directory = user_skills_dir()
    if not directory.is_dir():
        return {}
    found: dict[str, Skill] = {}
    for path in sorted(directory.glob("*.json")):
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("skill file must contain an object")
            skill = Skill.from_dict(raw, name=path.stem)
            found[skill.name] = skill
        except (OSError, ValueError) as exc:
            log.warning("skill %s skipped: %s", path.name, exc)
    return found


def load_skills() -> dict[str, Skill]:
    """Built-ins first; user skills override same-named built-ins."""
    merged = builtin_skills()
    merged.update(user_skills())
    return merged
