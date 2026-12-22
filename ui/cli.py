"""Main CLI loop: banner, slash commands, degradation without rich."""

from __future__ import annotations

import contextlib
import difflib
import os
import sys
from collections.abc import Callable

from core.config import LANGUAGES, MODES, Config, save_config
from core.events import EventBus
from core.i18n.translator import languages
from ui.theme import ansi, configure, styled
from utils.helpers import get_version

HELP = """\
Commands:
  /help                 this help
  /mode [auto|confirm]  show or switch execution mode
  /providers [...]      list | add | search | model | models | use | remove | test
  /key <id> <api-key>   сохранить API-ключ провайдера (без скрытого ввода)
  /ask <prompt>         one-shot LLM request through the fallback chain
  /projects             list projects in the workspace
  /open <name>          open (or create) a project
  /close                close the active project
  /delete <name>        delete a project (always asks)
  /export <name> [zip]  export project to zip (.git excluded)
  /history [N]          last N task records (default 10)
  /skills [name|on|off] list, inspect, enable, disable skills
  /agents               team composition and lead provider
  /deps [install ...]   language toolchains: status / install
  /github [...]         login | whoami | create | ls | read | pr
  /git [...]            init | status | add | commit | push | pull | remote | identity
  /secrets [scan|scrub] find / redact credentials in repo and journal
  /sandbox [mode]       isolation: restricted | bwrap
  /iters [1..10]        fix-loop iterations per task
  /lang [ru|en]         interface language; /langs lists them
  /update [check]       check for a new version and offer to update
  /version              print version
  /exit                 quit
Plain text (no slash) is a task for the agent team."""

_PROJECT_COMMANDS = ("projects", "open", "close", "delete", "export", "history")
_ALIASES = {"provider": "providers", "secret": "secrets", "language": "lang"}
_COMMANDS = (
    "help", "mode", "providers", "key", "ask", "projects", "open", "close", "delete",
    "export", "history", "skills", "agents", "deps", "github", "git", "secrets",
    "sandbox", "iters", "lang", "langs", "update", "version", "exit", "quit",
)


def _confirm(message: str) -> bool:
    try:
        answer = input(ansi(message + " ", "bold yellow"))
    except (EOFError, KeyboardInterrupt):
        return False
    return answer.strip().lower() in ("y", "yes", "д", "да")


def handle_command(line: str, cfg: Config, bus: EventBus, echo: Callable[[str], None],
                   *, console: object | None = None,
                   confirm: Callable[[str], bool] | None = None,
                   animate: bool | None = None,
                   ensure_key: object | None = None) -> bool:
    """Process one input line; return False when the loop must stop."""
    ask = confirm or _confirm
    bus.emit("user_input", text=line)
    if not line.startswith("/"):
        from ui.run_view import run_task

        run_task(line, cfg, bus, echo, console=console, confirm=ask, animate=animate)
        return True
    cmd, _, arg = line[1:].partition(" ")
    arg = arg.strip()
    cmd = _ALIASES.get(cmd, cmd)
    if cmd in ("exit", "quit"):
        return False
    if cmd == "help":
        echo(HELP)
    elif cmd == "version":
        echo(get_version())
    elif cmd == "langs":
        echo("languages: " + ", ".join(languages()))
    elif cmd == "lang":
        if not arg:
            echo(f"lang: {cfg.language}")
        elif arg in LANGUAGES:
            cfg.language = arg
            try:
                save_config(cfg)
            except OSError as exc:
                echo(f"warning: config not persisted: {exc}")
            echo(f"lang: {cfg.language}")
        else:
            echo("usage: /lang ru | /lang en")
    elif cmd == "mode":
        if not arg:
            echo(f"mode: {cfg.mode}")
        elif arg in MODES:
            cfg.mode = arg
            try:
                save_config(cfg)
            except OSError as exc:
                echo(f"warning: config not persisted: {exc}")
            bus.emit("mode_changed", mode=arg)
            echo(f"mode: {cfg.mode}")
        else:
            echo("usage: /mode auto | /mode confirm")
    elif cmd == "iters":
        if not arg:
            echo(f"iters: {cfg.max_iterations}")
        elif arg.isdigit() and 1 <= int(arg) <= 10:
            cfg.max_iterations = int(arg)
            try:
                save_config(cfg)
            except OSError as exc:
                echo(f"warning: config not persisted: {exc}")
            echo(f"iters: {cfg.max_iterations}")
        else:
            echo("usage: /iters 1..10")
    elif cmd == "providers":
        from ui.provider_picker import handle

        handle(arg, cfg, echo, ensure_key=ensure_key)
    elif cmd == "key":
        parts = arg.split(None, 1)
        if len(parts) < 2:
            echo("usage: /key <provider_id> <api-key>")
            echo("пример: /key mistral sk-...")
        else:
            from core.config import set_key, validate_key
            pid, value = parts[0].strip().lower(), parts[1].strip()
            err = validate_key(pid, value)
            if err:
                echo(f"ключ отклонён: {err}")
            else:
                set_key(pid, value)
                if not cfg.provider:
                    cfg.provider = pid
                    try:
                        save_config(cfg)
                    except OSError as exc:
                        echo(f"warning: config not persisted: {exc}")
                echo(f"ключ {pid} сохранён")
    elif cmd == "ask":
        if not arg:
            echo("usage: /ask <prompt>")
        else:
            from ui.provider_picker import ask

            ask(arg, cfg, echo, ask_confirm=ask)
    elif cmd == "skills":
        from ui.skills_view import handle

        handle(arg, cfg, echo)
    elif cmd == "agents":
        from ui.agent_picker import handle

        handle(arg, cfg, echo)
    elif cmd == "update":
        from ui.update_view import handle

        handle(arg, cfg, echo, confirm=ask)
    elif cmd == "deps":
        from ui.deps_view import handle

        handle(arg, cfg, echo, confirm=ask)
    elif cmd == "github":
        from ui.github_view import handle

        handle(arg, cfg, echo, confirm=ask)
    elif cmd == "git":
        from ui.git_view import handle

        handle(arg, cfg, echo, confirm=ask)
    elif cmd == "secrets":
        from ui.secrets_view import handle

        handle(arg, cfg, echo, confirm=ask)
    elif cmd == "sandbox":
        from ui.sandbox_view import handle

        handle(arg, cfg, echo)
    elif cmd in _PROJECT_COMMANDS:
        from ui.project_picker import handle

        handle(cmd, arg, cfg, echo, confirm=ask)
    else:
        near = difflib.get_close_matches(cmd, _COMMANDS, n=1, cutoff=0.6)
        if near:
            echo(f"unknown command: /{cmd}. Возможно, вы имели в виду: /{near[0]}")
        else:
            echo(f"unknown command: /{cmd}. Try /help.")
    return True


def _make_reader() -> Callable[[], str]:
    if sys.stdin.isatty():
        with contextlib.suppress(ImportError):
            from prompt_toolkit import PromptSession

            session = PromptSession()
            return lambda: session.prompt("ozvyx> ")
    return lambda: input("ozvyx> ")


def run(cfg: Config, bus: EventBus) -> int:
    console = None
    try:
        from rich.console import Console

        console = Console(markup=False, highlight=False)
        echo = console.print
    except ImportError:
        echo = print
    configure(console)
    if (sys.stdin.isatty() and sys.stdout.isatty()
            and not os.environ.get("OZVYX_PLAIN")):
        with contextlib.suppress(ImportError):
            from ui.tui import run_tui

            return run_tui(cfg, bus)
    echo(styled(f"OzvyXCoderTeam v{get_version()}", "bold cyan"))
    echo(styled(f"mode: {cfg.mode} | /help for commands", "bright_black"))
    read = _make_reader()
    while True:
        try:
            raw = read()
        except (EOFError, KeyboardInterrupt):
            echo("")
            return 0
        for line in raw.splitlines():
            line = line.strip()
            if line and not handle_command(line, cfg, bus, echo, console=console):
                return 0
