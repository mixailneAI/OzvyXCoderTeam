"""Colored output: rich Text when a console exists, ANSI on a TTY, plain otherwise."""

from __future__ import annotations

import sys

_ANSI = {
    "bold": "1", "dim": "2", "italic": "3", "underline": "4",
    "red": "31", "green": "32", "yellow": "33", "blue": "34",
    "magenta": "35", "cyan": "36", "white": "37",
    "bright_black": "90", "bright_red": "91", "bright_green": "92",
    "bright_yellow": "93", "bright_blue": "94", "bright_magenta": "95",
    "bright_cyan": "96", "bright_white": "97",
}

_console: object | None = None
_color = False


def configure(console: object | None = None, *, color: bool | None = None) -> None:
    global _console, _color
    _console = console
    _color = sys.stdout.isatty() if color is None else color


def color_enabled() -> bool:
    return _color


def ansi(text: str, style: str = "") -> str:
    """Always a plain str — safe for input() prompts and logs."""
    if not _color or not style:
        return text
    codes = [_ANSI[word] for word in style.split() if word in _ANSI]
    if not codes:
        return text
    return "\x1b[" + ";".join(codes) + "m" + text + "\x1b[0m"


def styled(text: str, style: str = "") -> object:
    """rich Text when a console is configured (no markup injection), else ANSI/plain."""
    if not _color or not style:
        return text
    if _console is not None:
        try:
            from rich.text import Text
        except ImportError:
            return ansi(text, style)
        return Text(text, style=style)
    return ansi(text, style)
