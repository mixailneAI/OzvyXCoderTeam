"""Self-update from the git checkout: throttled check, short fetch, explicit apply."""

from __future__ import annotations

import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from core.github import repo_ops
from core.platform import get_cache_dir
from utils.helpers import atomic_write_text

CHECK_INTERVAL = 24 * 3600
FETCH_TIMEOUT = 2.0


@dataclass
class UpdateInfo:
    available: bool
    commits: int
    detail: str


def stamp_path() -> Path:
    return get_cache_dir() / "update-check.stamp"


def should_check() -> bool:
    try:
        return (time.time() - stamp_path().stat().st_mtime) >= CHECK_INTERVAL
    except OSError:
        return True


def mark_checked() -> None:
    atomic_write_text(stamp_path(), str(int(time.time())) + "\n")


def _upstream(repo: Path) -> str:
    result = repo_ops.git(
        ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"], repo)
    name = result.stdout.strip()
    return name if result.ok and name else "origin/main"


def check(repo: Path, *, force: bool = False) -> UpdateInfo:
    """Never raises: a missing remote, offline fetch or bad ref is a skip, not a crash."""
    if not repo_ops.is_repo(repo):
        return UpdateInfo(False, 0, "not a git checkout")
    if not repo_ops.remote_url(repo):
        return UpdateInfo(False, 0, "no git remote")
    if not force and not should_check():
        return UpdateInfo(False, 0, "checked recently")
    mark_checked()
    fetched = repo_ops.git(["fetch", "--quiet", "origin"], repo, timeout=FETCH_TIMEOUT)
    if not fetched.ok:
        return UpdateInfo(False, 0, "offline or fetch failed")
    upstream = _upstream(repo)
    counted = repo_ops.git(["rev-list", "--count", f"HEAD..{upstream}"], repo)
    if not counted.ok:
        return UpdateInfo(False, 0, counted.output)
    try:
        commits = int(counted.stdout.strip() or "0")
    except ValueError:
        commits = 0
    return UpdateInfo(commits > 0, commits, upstream)


def changelog(repo: Path, limit: int = 30) -> str:
    path = repo / "CHANGELOG.md"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return ""
    return "\n".join(lines[:limit])


def apply(repo: Path, *, token: str | None = None) -> repo_ops.RunResult:
    return repo_ops.pull_rebase(repo, token=token)


def restart(repo: Path) -> None:
    """Replace this process with a fresh one running the updated code."""
    os.execv(sys.executable, [sys.executable, str(repo / "main.py"), *sys.argv[1:]])
