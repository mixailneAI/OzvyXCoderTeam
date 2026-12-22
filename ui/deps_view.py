"""/deps: toolchain status and explicit installation."""

from __future__ import annotations

from collections.abc import Callable

from core import deps
from core.config import Config

USAGE = "usage: /deps [install <tool> ...]"


def _status(echo: Callable[[str], None]) -> None:
    echo(f"platform: {deps.platform_label()}")
    for name, available, package in deps.status():
        mark = "ok" if available else "missing"
        echo(f"  {name:<8} {mark:<8} {package}")


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None) -> None:
    parts = arg.split()
    if not parts:
        _status(echo)
        return
    if parts[0] != "install" or len(parts) < 2:
        echo(USAGE)
        return
    ask = confirm if cfg.mode == "confirm" else None
    for name in parts[1:]:
        result = deps.ensure_tool(name, confirm=ask)
        echo(f"{name}: {'ok' if result.ok else 'failed'}")
        echo(result.report)
