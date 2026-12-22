"""Entry point. Normally started via the `ozvyxcoder` launcher."""

from __future__ import annotations

import logging
import sys

from core.config import load_config
from core.events import EventBus
from ui.cli import run
from utils.helpers import get_version

USAGE = "usage: ozvyxcoder [--version] [--help] [--no-update] (interactive; /help inside)"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--version" in args:
        print(get_version())
        return 0
    if "--help" in args or "-h" in args:
        print(USAGE)
        return 0
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")
    cfg = load_config()
    if cfg.auto_update and "--no-update" not in args:
        from ui.update_view import offer

        offer(cfg, print)
    return run(cfg, EventBus())


if __name__ == "__main__":
    raise SystemExit(main())
