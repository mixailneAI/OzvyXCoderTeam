"""/git: local repository operations for the active project."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from core import config as cfgmod
from core.config import Config
from core.github import repo_ops
from core.github.auth import get_token
from core.project.project import Project
from core.secrets import scan_tree
from ui.theme import styled

USAGE = ("usage: /git [init | status | add [paths] | commit <message> | push [--force] | "
         "pull | remote <url> | identity <name> <email>]")
DEFAULT_NAME = "OzvyXCoderTeam"
DEFAULT_EMAIL = "ozvyxcoder@localhost"


def _project(cfg: Config, echo: Callable[[str], None]) -> Project | None:
    if not cfg.active_project:
        echo("no active project. /open <name>")
        return None
    try:
        return Project.open(cfg.active_project)
    except (ValueError, FileNotFoundError) as exc:
        echo(str(exc))
        return None


def _identity(cfg: Config, echo: Callable[[str], None]) -> tuple[str, str]:
    if cfg.git_name and cfg.git_email:
        return cfg.git_name, cfg.git_email
    echo(f"warning: local identity {DEFAULT_NAME} <{DEFAULT_EMAIL}>; "
         "set yours with /git identity <name> <email>")
    return DEFAULT_NAME, DEFAULT_EMAIL


def _leaks(path: Path, echo: Callable[[str], None]) -> bool:
    leaks = scan_tree(path)
    if not leaks:
        return False
    echo(styled("secret-like content in: " + ", ".join(leaks[:5]) + "; refusing", "bold red"))
    return True


def _status(path: Path, echo: Callable[[str], None]) -> None:
    if not repo_ops.is_repo(path):
        echo("not a git repo. /git init")
        return
    branch = repo_ops.current_branch(path)
    echo(f"branch: {branch or '(no commits)'}")
    if not branch:
        echo("hint: add files, then /git commit <message>")
    echo(f"remote: {repo_ops.remote_url(path) or '(none)'}")
    dirty = [line for line in repo_ops.status(path).splitlines() if line.strip()]
    echo(f"changed: {len(dirty)}")
    conflicts = repo_ops.conflicted_files(path)
    if conflicts:
        echo("conflicts: " + ", ".join(conflicts))


def _commit(path: Path, cfg: Config, message: str, echo: Callable[[str], None],
            confirm: Callable[[str], bool]) -> None:
    if cfg.mode == "confirm" and not confirm(f"Commit '{message}'? [y/n]"):
        echo("cancelled")
        return
    if not repo_ops.status(path).strip():
        echo(styled("nothing to commit (no changes in project)", "yellow"))
        return
    if _leaks(path, echo):
        return
    name, email = _identity(cfg, echo)
    repo_ops.ensure_identity(path, name, email)
    added = repo_ops.add(path)
    if not added.ok:
        echo(styled(added.output, "bold red"))
        return
    result = repo_ops.commit(path, message)
    echo(styled("committed", "bold green") if result.ok else styled(result.output, "bold red"))


def _push(path: Path, cfg: Config, force: bool, echo: Callable[[str], None],
          confirm: Callable[[str], bool], token: str | None) -> None:
    if not repo_ops.remote_url(path):
        echo("no remote. /git remote <url>")
        return
    question = "Force-push (rewrites remote history)?" if force else "Push to remote?"
    if (force or cfg.mode == "confirm") and not confirm(f"{question} [y/n]"):
        echo("cancelled")
        return
    result = repo_ops.push(path, force=force, token=token)
    echo(styled("pushed", "bold green") if result.ok else styled(result.output, "bold red"))


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None) -> None:
    confirm = confirm or (lambda message: False)
    parts = arg.split()
    sub = parts[0] if parts else "status"
    rest = parts[1:]
    if sub == "identity":
        if len(rest) < 2:
            echo("usage: /git identity <name> <email>")
            return
        cfg.git_name, cfg.git_email = rest[0], rest[1]
        try:
            cfgmod.save_config(cfg)
        except OSError as exc:
            echo(f"warning: config not persisted: {exc}")
        echo(f"identity: {cfg.git_name} <{cfg.git_email}>")
        return
    project = _project(cfg, echo)
    if project is None:
        return
    path = project.path
    token = get_token(interactive=False)
    if sub == "init":
        result = repo_ops.init(path)
        echo(styled("initialized", "green") if result.ok else styled(result.output, "bold red"))
        return
    if sub == "status":
        _status(path, echo)
        return
    if sub == "add":
        if _leaks(path, echo):
            return
        result = repo_ops.add(path, rest or None)
        echo(styled("staged", "green") if result.ok else styled(result.output, "bold red"))
        return
    if sub == "commit" and rest:
        _commit(path, cfg, " ".join(rest), echo, confirm)
        return
    if sub == "push":
        _push(path, cfg, "--force" in rest, echo, confirm, token)
        return
    if sub == "pull":
        if cfg.mode == "confirm" and not confirm(
            "Pull with rebase (rewrites local commits)? [y/n]"
        ):
            echo("cancelled")
            return
        result = repo_ops.pull_rebase(path, token=token)
        echo(styled("pulled", "green") if result.ok else styled(result.output, "bold red"))
        return
    if sub == "remote" and rest:
        if cfg.mode == "confirm" and not confirm(f"Set remote to {rest[0]}? [y/n]"):
            echo("cancelled")
            return
        result = repo_ops.set_remote(path, rest[0])
        echo("remote set" if result.ok else styled(result.output, "bold red"))
        return
    echo(USAGE)
