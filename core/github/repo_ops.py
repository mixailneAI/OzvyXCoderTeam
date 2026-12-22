"""Local git operations. Token travels via env config, never in argv or URLs."""

from __future__ import annotations

from pathlib import Path

from core.github.auth import basic_auth, redact
from executors.runners import RunResult, run_command

GIT_TIMEOUT = 120.0
_BASE_ENV = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ASKPASS": "echo",
    "SSH_ASKPASS": "echo",
    "GIT_EDITOR": "true",
    "GIT_MERGE_AUTOEDIT": "no",
}


def git(args: list[str], cwd: Path, *, token: str | None = None,
        timeout: float = GIT_TIMEOUT) -> RunResult:
    """One git call; credentials go through env config, output is redacted."""
    env = dict(_BASE_ENV)
    if token:
        env["GIT_CONFIG_COUNT"] = "1"
        env["GIT_CONFIG_KEY_0"] = "http.extraHeader"
        env["GIT_CONFIG_VALUE_0"] = f"Authorization: Basic {basic_auth(token)}"
    result = run_command(["git", *args], cwd, timeout, env=env)
    if token:
        return RunResult(result.command, result.exit_code,
                         redact(result.stdout, token), redact(result.stderr, token),
                         result.timed_out)
    return result


def is_repo(path: Path) -> bool:
    return git(["rev-parse", "--git-dir"], path).ok


def init(path: Path, branch: str = "main") -> RunResult:
    path.mkdir(parents=True, exist_ok=True)
    return git(["init", "-b", branch], path)


def clone(url: str, dest: Path, *, token: str | None = None) -> RunResult:
    dest.parent.mkdir(parents=True, exist_ok=True)
    return git(["clone", url, str(dest)], dest.parent, token=token)


def current_branch(path: Path) -> str:
    result = git(["rev-parse", "--abbrev-ref", "HEAD"], path)
    return result.stdout.strip() if result.ok else ""


def status(path: Path) -> str:
    return git(["status", "--porcelain"], path).stdout


def ensure_identity(path: Path, name: str, email: str) -> bool:
    """Set repo-local identity only when missing. True when config was written."""
    if git(["config", "user.email"], path).stdout.strip():
        return False
    git(["config", "user.name", name], path)
    git(["config", "user.email", email], path)
    return True


def add(path: Path, paths: list[str] | None = None) -> RunResult:
    return git(["add", "--", *(paths or ["."])], path)


def commit(path: Path, message: str) -> RunResult:
    return git(["commit", "-m", message], path)


def remote_url(path: Path, remote: str = "origin") -> str:
    result = git(["remote", "get-url", remote], path)
    return result.stdout.strip() if result.ok else ""


def set_remote(path: Path, url: str, remote: str = "origin") -> RunResult:
    if remote_url(path, remote):
        return git(["remote", "set-url", remote, url], path)
    return git(["remote", "add", remote, url], path)


def conflicted_files(path: Path) -> list[str]:
    result = git(["diff", "--name-only", "--diff-filter=U"], path)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def pull_rebase(path: Path, remote: str = "origin", branch: str = "", *,
                token: str | None = None) -> RunResult:
    args = ["pull", "--rebase", remote]
    if branch:
        args.append(branch)
    return git(args, path, token=token)


def push(path: Path, remote: str = "origin", branch: str = "", *,
         force: bool = False, token: str | None = None,
         retry_on_reject: bool = True) -> RunResult:
    """Push; on non-fast-forward rebase once and retry (spec 8.2)."""
    target = branch or current_branch(path)
    if not target:
        return RunResult([], -1, "", "no branch to push (make a commit first)")
    args = ["push", "--set-upstream", remote, target]
    if force:
        args.append("--force-with-lease")
    result = git(args, path, token=token)
    if result.ok or force or not retry_on_reject:
        return result
    if "fetch first" not in result.output and "non-fast-forward" not in result.output:
        return result
    rebased = pull_rebase(path, remote, target, token=token)
    if not rebased.ok:
        return rebased
    return git(args, path, token=token)


def rebase_continue(path: Path) -> RunResult:
    return git(["rebase", "--continue"], path)


def rebase_abort(path: Path) -> RunResult:
    return git(["rebase", "--abort"], path)
