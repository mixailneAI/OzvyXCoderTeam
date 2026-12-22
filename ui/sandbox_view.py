"""/sandbox: show and switch the execution isolation mode."""

from __future__ import annotations

from collections.abc import Callable

from core import config as cfgmod
from core.config import Config
from core.sandbox.isolation import MODES, describe
from ui.theme import styled

USAGE = "usage: /sandbox [restricted | bwrap]"


def handle(arg: str, cfg: Config, echo: Callable[[str], None]) -> None:
    mode = arg.strip()
    if not mode:
        for line in describe(cfg.sandbox):
            echo(line)
        return
    if mode not in MODES:
        echo(USAGE)
        return
    cfg.sandbox = mode
    try:
        cfgmod.save_config(cfg)
    except OSError as exc:
        echo(f"warning: config not persisted: {exc}")
    echo(styled(f"sandbox: {mode}", "bold green"))
    for line in describe(mode):
        echo(line)
