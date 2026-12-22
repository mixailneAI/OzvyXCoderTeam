"""/secrets: scan the repo and journal for credentials; redact on request."""

from __future__ import annotations

from collections.abc import Callable

from core.config import Config
from core.secrets import scan_tree, scrub_tree
from ui.theme import styled
from utils.helpers import repo_root

USAGE = "usage: /secrets [scan | scrub]"


def _report(echo: Callable[[str], None], title: str, files: list[str]) -> None:
    echo(title)
    for rel in files[:20]:
        echo(f"  {rel}")
    if len(files) > 20:
        echo(f"  ... and {len(files) - 20} more")


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None) -> None:
    parts = arg.split()
    sub = parts[0] if parts else "scan"
    root = repo_root()
    if sub == "scan":
        leaks = scan_tree(root)
        if not leaks:
            echo(styled("no secrets found in repo or journal", "bold green"))
            return
        _report(echo, styled(f"secret-like content in {len(leaks)} file(s):", "bold red"), leaks)
        echo("run /secrets scrub to redact")
        return
    if sub == "scrub":
        ask = confirm or (lambda message: False)
        if cfg.mode == "confirm" and not ask("Redact secrets in repo files? [y/n]"):
            echo("cancelled")
            return
        changed = scrub_tree(root)
        if not changed:
            echo(styled("nothing to redact", "bold green"))
            return
        _report(echo, styled(f"redacted {len(changed)} file(s)", "bold green"), changed)
        return
    echo(USAGE)
