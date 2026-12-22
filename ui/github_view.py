"""/github: token, whoami, create repo, read other repos, PR (remote API only)."""

from __future__ import annotations

from collections.abc import Callable

from core import config as cfgmod
from core.config import Config
from core.github import credentials
from core.github.auth import get_token, token_status
from core.github.client import GitHubClient, GitHubError

USAGE = ("usage: /github [login | whoami | create <name> [--private] | "
         "ls <owner/repo> [path] | read <owner/repo> <path> | "
         "pr <owner/repo> <head> <base> <title>]")


def _client(echo: Callable[[str], None]) -> GitHubClient | None:
    token = get_token(interactive=False)
    if not token:
        echo("No GitHub token. /github login")
        return None
    return GitHubClient(token)


def _split_repo(text: str) -> tuple[str, str] | None:
    owner, _, name = text.partition("/")
    return (owner, name) if owner and name else None


def _dispatch(sub: str, rest: list[str], api: GitHubClient, cfg: Config,
              echo: Callable[[str], None], confirm: Callable[[str], bool]) -> None:
    if sub == "whoami":
        echo(f"authenticated as: {api.whoami()}")
        return
    if sub == "create" and rest:
        name = rest[0]
        private = "--private" in rest[1:]
        if cfg.mode == "confirm" and not confirm(
            f"Create GitHub repo '{name}' (private={private})? [y/n]"
        ):
            echo("cancelled")
            return
        repo = api.create_repo(name, private=private)
        echo(f"created: {repo.get('full_name')} {repo.get('html_url')}")
        return
    if sub in ("ls", "read", "pr") and rest:
        repo = _split_repo(rest[0])
        if repo is None:
            echo("repo must be owner/name")
            return
        owner, name = repo
        if sub == "ls":
            path = rest[1] if len(rest) > 1 else ""
            for item in api.list_files(owner, name, path):
                echo(f"  {str(item.get('type', '?')):<5} {item.get('path')}")
            return
        if sub == "read" and len(rest) > 1:
            echo(api.read_file(owner, name, rest[1]))
            return
        if sub == "pr" and len(rest) > 3:
            head, base, title = rest[1], rest[2], " ".join(rest[3:])
            if cfg.mode == "confirm" and not confirm(
                f"Open PR {head} -> {base} in {owner}/{name}? [y/n]"
            ):
                echo("cancelled")
                return
            pull = api.create_pr(owner, name, title=title, body="", head=head, base=base)
            echo(f"pr: {pull.get('html_url')}")
            return
    echo(USAGE)


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           confirm: Callable[[str], bool] | None = None,
           client: GitHubClient | None = None) -> None:
    confirm = confirm or (lambda message: False)
    parts = arg.split()
    sub = parts[0] if parts else ""
    if not sub:
        echo(f"token: {token_status()}")
        echo(USAGE)
        return
    if sub == "login":
        _login(cfg, echo, confirm)
        return
    api = client if client is not None else _client(echo)
    if api is None:
        return
    try:
        _dispatch(sub, parts[1:], api, cfg, echo, confirm)
    except GitHubError as exc:
        echo(f"github: {exc}")


def _login(cfg: Config, echo: Callable[[str], None],
           confirm: Callable[[str], bool]) -> None:
    """Import a device credential explicitly, or fall back to a masked prompt."""
    if cfgmod.get_key("github"):
        echo("token already stored in ~/.ozvyx/key.txt")
        return
    found = credentials.discover()
    if found is not None:
        if cfg.mode == "auto" or confirm(f"Use GitHub token from {found.source}? [y/n]"):
            cfgmod.set_key("github", found.token)
            echo(f"token imported from {found.source}")
        else:
            echo("login skipped")
        return
    token = cfgmod.ensure_key("github", "GitHub", interactive=True)
    echo("token stored" if token else "login skipped")
