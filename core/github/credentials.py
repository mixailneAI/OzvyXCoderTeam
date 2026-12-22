"""Reuse credentials already present on the device instead of asking again.

Order: our store -> env -> gh CLI -> git credential helper -> ~/.git-credentials.
Tokens are never printed or logged; only the source label is exposed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from core import config as cfgmod

TIMEOUT = 5.0
ENV_VARS = ("GITHUB_TOKEN", "GH_TOKEN")
_NO_PROMPT = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ASKPASS": "echo",
    "SSH_ASKPASS": "echo",
    "GCM_INTERACTIVE": "never",
}


@dataclass(frozen=True)
class Discovery:
    token: str
    source: str


def _run(command: list[str], stdin: str | None = None) -> str | None:
    """Output of a credential command, or None. Never raises, never logs output."""
    if shutil.which(command[0]) is None:
        return None
    env = dict(os.environ, **_NO_PROMPT)
    try:
        done = subprocess.run(
            command,
            input=stdin,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
            env=env,
            shell=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout


def from_env() -> Discovery | None:
    for name in ENV_VARS:
        value = (os.environ.get(name) or "").strip()
        if value:
            return Discovery(value, f"env {name}")
    return None


def from_gh() -> Discovery | None:
    token = (_run(["gh", "auth", "token"]) or "").strip()
    return Discovery(token, "gh CLI") if token else None


def from_git_helper() -> Discovery | None:
    output = _run(["git", "credential", "fill"], stdin="protocol=https\nhost=github.com\n\n")
    for line in (output or "").splitlines():
        key, _, value = line.partition("=")
        if key == "password" and value.strip():
            return Discovery(value.strip(), "git credential helper")
    return None


def _token_from_url(url: str) -> str:
    """https://user:token@github.com -> token; empty when absent or other host."""
    scheme, sep, rest = url.partition("://")
    if not sep or scheme not in ("https", "http"):
        return ""
    authority, _, host = rest.rpartition("@")
    if not host or "github.com" not in host:
        return ""
    _, colon, secret = authority.partition(":")
    return secret if colon else ""


def from_credentials_file() -> Discovery | None:
    try:
        text = (Path.home() / ".git-credentials").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    for line in text.splitlines():
        token = _token_from_url(line.strip())
        if token:
            return Discovery(token, "~/.git-credentials")
    return None


def discover() -> Discovery | None:
    return from_env() or from_gh() or from_git_helper() or from_credentials_file()


def resolve_token(*, interactive: bool | None = None) -> Discovery | None:
    """Stored key first, then device credentials, then (optionally) a masked prompt."""
    stored = cfgmod.get_key("github")
    if stored:
        return Discovery(stored, "stored ~/.ozvyx/key.txt")
    found = discover()
    if found is not None:
        return found
    token = cfgmod.ensure_key("github", "GitHub", interactive=interactive)
    return Discovery(token, "stored ~/.ozvyx/key.txt") if token else None
