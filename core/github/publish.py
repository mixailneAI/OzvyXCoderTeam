"""Publish a finished project: init -> identity -> add -> commit -> optional push."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from core.config import Config
from core.github import repo_ops
from core.github.auth import get_token
from core.project.project import Project
from core.secrets import scan_tree

DEFAULT_NAME = "OzvyXCoderTeam"
DEFAULT_EMAIL = "ozvyxcoder@localhost"


@dataclass
class PublishResult:
    committed: bool = False
    pushed: bool = False
    detail: str = ""


def publish(project: Project, cfg: Config, *, echo: Callable[[str], None],
            confirm: Callable[[str], bool] | None = None,
            message: str = "", push: bool | None = None) -> PublishResult:
    """Commit local work; push only when a remote exists and pushing is enabled."""
    confirm = confirm or (lambda text: False)
    path = project.path
    if not repo_ops.is_repo(path):
        started = repo_ops.init(path)
        if not started.ok:
            return PublishResult(detail=started.output)
    name = cfg.git_name or DEFAULT_NAME
    email = cfg.git_email or DEFAULT_EMAIL
    if not (cfg.git_name and cfg.git_email):
        echo(f"warning: local identity {name} <{email}>; set /git identity <name> <email>")
    repo_ops.ensure_identity(path, name, email)
    if not repo_ops.status(path).strip():
        return PublishResult(detail="nothing to commit")
    leaks = scan_tree(path)
    if leaks:
        return PublishResult(detail="secret-like content in: " + ", ".join(leaks[:5]))
    text = message.strip() or f"Update {project.name}"
    if cfg.mode == "confirm" and not confirm(f"Commit '{text}' in {project.name}? [y/n]"):
        return PublishResult(detail="commit cancelled")
    added = repo_ops.add(path)
    if not added.ok:
        return PublishResult(detail=added.output)
    committed = repo_ops.commit(path, text)
    if not committed.ok:
        return PublishResult(detail=committed.output)
    result = PublishResult(committed=True, detail="committed")
    want_push = cfg.auto_push if push is None else push
    if not want_push:
        return result
    if not repo_ops.remote_url(path):
        result.detail = "committed; no remote (/git remote <url>)"
        return result
    if cfg.mode == "confirm" and not confirm(f"Push {project.name} to remote? [y/n]"):
        result.detail = "committed; push cancelled"
        return result
    pushed = repo_ops.push(path, token=get_token(interactive=False))
    result.pushed = pushed.ok
    result.detail = ("committed and pushed" if pushed.ok
                     else f"committed; push failed: {pushed.output}")
    return result
