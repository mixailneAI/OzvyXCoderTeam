"""/skills: list, inspect, enable and disable skills."""

from __future__ import annotations

from collections.abc import Callable

from core import config as cfgmod
from core.config import Config
from core.i18n.translator import t
from core.skills.loader import load_skills
from ui.theme import styled

USAGE = "usage: /skills [active | <name> | search <query> | on <name> | off <name>]"
LIST_LIMIT = 40


def _persist(cfg: Config, echo: Callable[[str], None]) -> None:
    try:
        cfgmod.save_config(cfg)
    except OSError as exc:
        echo(f"warning: config not persisted: {exc}")


def _list(cfg: Config, echo: Callable[[str], None]) -> None:
    skills = load_skills()
    if not skills:
        echo(t("skills_empty", cfg.language))
        return
    echo(t("skills_title", cfg.language) + f" {len(skills)}")
    names = sorted(skills)
    active = [name for name in names if name in cfg.skills]
    rest = [name for name in names if name not in cfg.skills]
    ordered = active + rest
    for name in ordered[:LIST_LIMIT]:
        mark = "*" if name in cfg.skills else " "
        echo(f" {mark} {name:<16} {skills[name].description}")
    if len(ordered) > LIST_LIMIT:
        echo(f"  ... ещё {len(ordered) - LIST_LIMIT}; /skills search <запрос>")


def _detail(name: str, cfg: Config, echo: Callable[[str], None]) -> None:
    skill = load_skills().get(name)
    if skill is None:
        echo(t("skill_unknown", cfg.language, name=name))
        return
    echo(f"{skill.name}: {skill.description}")
    if skill.tools:
        echo("  tools: " + ", ".join(skill.tools))
    if skill.extra_flags:
        echo("  flags: " + ", ".join(f"{k}={v}" for k, v in skill.extra_flags.items()))
    if name == "mcp":
        echo(styled(t("mcp_unavailable", cfg.language), "yellow"))
    echo("  active: " + ("yes" if name in cfg.skills else "no"))


def handle(arg: str, cfg: Config, echo: Callable[[str], None]) -> None:
    parts = arg.split()
    if not parts:
        _list(cfg, echo)
        return
    if parts[0] == "active":
        skills = load_skills()
        chosen = [name for name in sorted(cfg.skills) if name in skills]
        if not chosen:
            echo("нет включённых скиллов; /skills on <имя>")
            return
        for name in chosen:
            echo(f" * {name:<16} {skills[name].description}")
        return
    if parts[0] == "search" and len(parts) > 1:
        query = " ".join(parts[1:]).lower()
        hits = [name for name, skill in sorted(load_skills().items())
                if query in name.lower() or query in skill.description.lower()]
        echo("\n".join(f"  {name}" for name in hits) if hits else "nothing found")
        return
    if parts[0] in ("on", "off"):
        if len(parts) != 2:
            echo(USAGE)
            return
        name = parts[1]
        if name not in load_skills():
            echo(t("skill_unknown", cfg.language, name=name))
            return
        active = list(cfg.skills)
        if parts[0] == "on":
            if name not in active:
                active.append(name)
            cfg.skills = active
            _persist(cfg, echo)
            echo(styled(t("skill_added", cfg.language, name=name), "green"))
        else:
            cfg.skills = [x for x in active if x != name]
            _persist(cfg, echo)
            echo(t("skill_removed", cfg.language, name=name))
        return
    if len(parts) == 1:
        _detail(parts[0], cfg, echo)
        return
    echo(USAGE)
