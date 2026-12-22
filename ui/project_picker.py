"""/projects /open /close /delete /export /history: workspace and task history."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from core import config as cfgmod
from core.config import Config
from core.history import history
from core.project.project import Project
from core.workspace import workspace
from utils.exporter import export_zip


def _persist(cfg: Config, echo: Callable[[str], None]) -> None:
    try:
        cfgmod.save_config(cfg)
    except OSError as exc:
        echo(f"warning: config not persisted: {exc}")


def _list(cfg: Config, echo: Callable[[str], None]) -> None:
    names = workspace.list_projects()
    echo(f"workspace: {workspace.workspace_root()}")
    if not names:
        echo("No projects yet. /open <name>")
        return
    for name in names:
        marker = " (active)" if name == cfg.active_project else ""
        echo(f"  {name}{marker}")


def _open(arg: str, cfg: Config, echo: Callable[[str], None]) -> None:
    if not arg:
        echo("usage: /open <name>")
        return
    try:
        workspace.validate_name(arg)
    except ValueError as exc:
        echo(str(exc))
        return
    try:
        project = Project.open(arg)
    except FileNotFoundError:
        try:
            project = Project.create(arg)
        except OSError as exc:
            echo(f"cannot create project: {exc}")
            return
        echo(f"created: {project.path}")
    cfg.active_project = project.name
    _persist(cfg, echo)
    echo(f"opened: {project.name} ({project.path})")


def _close(cfg: Config, echo: Callable[[str], None]) -> None:
    if not cfg.active_project:
        echo("no active project")
        return
    name = cfg.active_project
    cfg.active_project = ""
    _persist(cfg, echo)
    echo(f"closed: {name}")


def _delete(arg: str, cfg: Config, echo: Callable[[str], None],
            confirm: Callable[[str], bool]) -> None:
    if not arg:
        echo("usage: /delete <name>")
        return
    try:
        workspace.validate_name(arg)
        path = workspace.project_dir(arg)
    except ValueError as exc:
        echo(str(exc))
        return
    if not path.is_dir():
        echo(f"project not found: {arg}")
        return
    if not confirm(f"Delete project '{arg}' and ALL its files? [y/n]"):
        echo(f"kept: {arg}")
        return
    try:
        workspace.delete(arg)
    except OSError as exc:
        echo(f"cannot delete: {exc}")
        return
    if cfg.active_project == arg:
        cfg.active_project = ""
        _persist(cfg, echo)
    echo(f"deleted: {arg}")


def _export(arg: str, echo: Callable[[str], None]) -> None:
    parts = arg.split()
    if not parts:
        echo("usage: /export <name> [dest.zip]")
        return
    name = parts[0]
    try:
        project = Project.open(name)
    except (ValueError, FileNotFoundError) as exc:
        echo(str(exc))
        return
    dest = (Path(parts[1]).expanduser() if len(parts) > 1
            else workspace.workspace_root() / f"{name}.zip")
    try:
        result = export_zip(project.path, dest)
    except (ValueError, OSError) as exc:
        echo(f"export failed: {exc}")
        return
    echo(f"exported: {result} (.git excluded)")


def _history(arg: str, echo: Callable[[str], None]) -> None:
    limit = max(1, int(arg)) if arg.isdigit() else 10
    entries = history.load(limit)
    if not entries:
        echo("history is empty")
        return
    for entry in entries:
        line = f"{entry.ts} [{entry.status}] {entry.task}"
        if entry.project:
            line += f" ({entry.project})"
        if entry.detail:
            line += f" | {entry.detail}"
        echo(line)


def handle(cmd: str, arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None) -> None:
    confirm = confirm or (lambda message: False)
    if cmd == "projects":
        _list(cfg, echo)
    elif cmd == "open":
        _open(arg, cfg, echo)
    elif cmd == "close":
        _close(cfg, echo)
    elif cmd == "delete":
        _delete(arg, cfg, echo, confirm)
    elif cmd == "export":
        _export(arg, echo)
    elif cmd == "history":
        _history(arg, echo)
    else:
        echo(f"unknown project command: {cmd}")
