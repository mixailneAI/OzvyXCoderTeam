"""Read-only GitHub access for agents; credentials stay in the runtime."""

from __future__ import annotations

import re

from core.github.auth import get_token
from core.github.client import GitHubClient, GitHubError

_SLUG = re.compile(r"^([\w.-]+)/([\w.-]+)$")


def parse_repo(text: str) -> tuple[str, str] | None:
    """Accept owner/name or a github.com URL (with or without .git)."""
    value = text.strip().removesuffix(".git")
    match = _SLUG.match(value)
    if match:
        return match.group(1), match.group(2)
    for prefix in ("https://github.com/", "http://github.com/", "git@github.com:"):
        if value.startswith(prefix):
            match = _SLUG.match(value[len(prefix):])
            if match:
                return match.group(1), match.group(2)
    return None


def _client() -> GitHubClient:
    token = get_token(interactive=False)
    if not token:
        raise GitHubError("no GitHub token available; /github login", kind="permanent")
    return GitHubClient(token)


def list_repo(repo: str, path: str = "") -> list[str]:
    parsed = parse_repo(repo)
    if parsed is None:
        raise GitHubError(f"cannot parse repository: {repo}", kind="permanent")
    owner, name = parsed
    return [str(item.get("path", "")) for item in _client().list_files(owner, name, path)]


def read_file(repo: str, path: str) -> str:
    parsed = parse_repo(repo)
    if parsed is None:
        raise GitHubError(f"cannot parse repository: {repo}", kind="permanent")
    owner, name = parsed
    return _client().read_file(owner, name, path)


def tree(repo: str) -> list[str]:
    parsed = parse_repo(repo)
    if parsed is None:
        raise GitHubError(f"cannot parse repository: {repo}", kind="permanent")
    owner, name = parsed
    return _client().get_tree(owner, name)
