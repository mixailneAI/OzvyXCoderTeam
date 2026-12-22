"""/update and the startup update offer."""

from __future__ import annotations

from collections.abc import Callable

from core import updater
from core.config import Config
from core.github.auth import get_token
from core.i18n.translator import t
from ui.theme import styled
from utils.helpers import repo_root

USAGE = "usage: /update [check]"


def _ask(message: str) -> bool:
    try:
        return input(message + " ").strip().lower() in ("y", "yes", "д", "да")
    except (EOFError, KeyboardInterrupt):
        return False


def offer(cfg: Config, echo: Callable[[str], None], *,
          confirm: Callable[[str], bool] | None = None, force: bool = False) -> bool:
    """Check, show changelog, ask, apply, restart. Never updates without consent."""
    repo = repo_root()
    info = updater.check(repo, force=force)
    if not info.available:
        if force:
            echo(f"{t('update_offline', cfg.language)} ({info.detail})")
        return False
    echo(styled(t("update_available", cfg.language, count=info.commits), "bold yellow"))
    text = updater.changelog(repo)
    if text:
        echo(text)
    ask = confirm or _ask
    if not ask(t("update_question", cfg.language)):
        echo(t("update_skipped", cfg.language))
        return False
    result = updater.apply(repo, token=get_token(interactive=False))
    if not result.ok:
        echo(styled(result.output, "bold red"))
        return False
    echo(styled(t("update_done", cfg.language), "bold green"))
    updater.restart(repo)
    return True


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None) -> None:
    parts = arg.split()
    if parts and parts[0] != "check":
        echo(USAGE)
        return
    offer(cfg, echo, confirm=confirm, force=True)
