"""Task execution view: provider fallback + agent team + stage progress."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable

from core.config import Config
from core.events import EventBus
from core.github.publish import publish
from core.llm_providers import PROVIDERS, LLMError
from core.skills.loader import load_skills
from core.provider_catalog.catalog import Catalog, load_catalog
from core.team.agent_registry import AgentRegistry
from core.team.fallback import FallbackManager, FallbackProvider, build_order
from core.team.team_lead import TeamLead
from core.workspace import workspace
from ui.live_panel import StagePanel
from ui.provider_picker import build_factory, configured_ids
from ui.theme import styled
from ui.verify import commands

GREETINGS = {
    "привет", "приветик", "прив", "ку", "здравствуй", "здравствуйте",
    "добрый день", "добрый вечер", "доброе утро", "hi", "hello", "hey", "yo",
}


def smalltalk_reply(task: str, cfg: Config) -> str | None:
    """Приветствие — не задача: отвечаем сразу, не тратя запрос к модели."""
    key = task.strip().lower().strip("!.,?")
    if key not in GREETINGS:
        return None
    where = f" в проекте {cfg.active_project}" if cfg.active_project else ""
    return ("Привет! Опиши задачу словами — например: "
            "«напиши калькулятор на python с тестами». "
            f"Команда агентов выполнит её{where}. /help — все команды.")


def run_task(task: str, cfg: Config, bus: EventBus, echo: Callable[[str], None], *,
             console: object | None = None,
             confirm: Callable[[str], bool] | None = None,
             animate: bool | None = None) -> None:
    """console kept for call compatibility; the stage panel writes directly."""
    greeting = smalltalk_reply(task, cfg)
    if greeting is not None:
        echo(styled(greeting, "bold cyan"))
        return
    configured = configured_ids()
    if not configured:
        echo("No providers configured. /providers add <id>")
        return
    order = build_order(cfg.provider, cfg.fallback_order, configured)
    cat = load_catalog() if any(pid not in PROVIDERS for pid in order) else Catalog({}, "empty")
    ask = confirm if cfg.mode == "confirm" else None
    if animate is None:
        animate = cfg.mode != "confirm" and sys.stdout.isatty()
    panel = StagePanel(bus, echo=echo, language=cfg.language, enabled=animate)
    manager = FallbackManager(order, build_factory(cfg, cat), ask=ask,
                              notify=lambda message: panel.write(styled(message, "yellow")))
    available = load_skills()
    active = [available[name] for name in cfg.skills if name in available]
    registry = AgentRegistry(FallbackProvider(manager), skills=active)
    logger = logging.getLogger("core.team.fallback")
    previous = logger.level
    logger.setLevel(logging.ERROR)
    try:
        with panel:
            lead = TeamLead(registry, cfg, bus, confirm=confirm, echo=panel.write,
                            publisher=lambda project, task: publish(
                                project, cfg, echo=panel.write, confirm=confirm, message=task))
            try:
                result = lead.run(task)
            except LLMError as exc:
                panel.write(styled(str(exc), "bold red"))
                return
            except (OSError, ValueError) as exc:
                panel.write(styled(f"task failed: {exc}", "bold red"))
                return
    finally:
        logger.setLevel(previous)
    if result.verdict == "CLARIFY":
        echo(styled("Уточни задачу и отправь снова.", "bold yellow"))
    elif result.verdict == "SHIP":
        echo(styled(f"SHIP ✓  {result.summary or 'готово'}", "bold green"))
        if result.files:
            echo(styled("файлы: " + ", ".join(result.files), "green"))
        for line in commands(workspace.project_dir(result.project), result.files):
            echo("  " + line)
    else:
        tone = "bold yellow" if result.verdict == "FIX FIRST" else "bold red"
        echo(styled(f"{result.verdict} — {result.summary} "
                    f"(iter {result.iterations})", tone))
        blob = (result.summary or "") + " " + " ".join(result.failures or [])
        if "429" in blob or "rate" in blob.lower():
            echo(styled("Подсказка: free tier Mistral — подожди 2–5 мин и повтори.",
                        "yellow"))
