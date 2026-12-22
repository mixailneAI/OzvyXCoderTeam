"""Config (~/.ozvyx/config.json) and secrets (~/.ozvyx/key.txt, mode 0600).

key.txt: one `name=value` per line (`github=ghp_...`, `mistral=...`).
Plaintext in v1.0 (like ~/.netrc); OS keychain is planned for v1.1.
Keys are never logged, printed, committed or put into LLM prompts.
"""

from __future__ import annotations

import getpass
import json
import logging
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from core.platform import get_config_dir
from utils.helpers import atomic_write_text

log = logging.getLogger(__name__)

MODES = ("confirm", "auto")
LANGUAGES = ("en", "ru")
_GITHUB_PREFIXES = ("ghp_", "github_pat_")


@dataclass
class Config:
    mode: str = "confirm"
    language: str = "ru"
    provider: str = ""
    model: str = ""
    fallback_order: list[str] = field(default_factory=list)
    auto_update: bool = True
    active_project: str = ""
    git_name: str = ""
    git_email: str = ""
    auto_push: bool = False
    max_iterations: int = 5
    sandbox: str = "restricted"
    skills: list[str] = field(default_factory=list)

    def validate(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}, got {self.mode!r}")
        if self.language not in LANGUAGES:
            raise ValueError(f"language must be one of {LANGUAGES}, got {self.language!r}")
        for name in ("provider", "model", "active_project", "git_name", "git_email"):
            if not isinstance(getattr(self, name), str):
                raise ValueError(f"{name} must be a string")
        if not isinstance(self.fallback_order, list) or not all(
            isinstance(item, str) for item in self.fallback_order
        ):
            raise ValueError("fallback_order must be a list of provider ids")
        if not isinstance(self.auto_update, bool):
            raise ValueError("auto_update must be a bool")
        if not isinstance(self.auto_push, bool):
            raise ValueError("auto_push must be a bool")
        if not isinstance(self.max_iterations, int) or not 1 <= self.max_iterations <= 10:
            raise ValueError("max_iterations must be an int in 1..10")
        if self.sandbox not in ("restricted", "bwrap"):
            raise ValueError("sandbox must be restricted or bwrap")
        if not isinstance(self.skills, list) or not all(
            isinstance(item, str) for item in self.skills
        ):
            raise ValueError("skills must be a list of skill names")


def config_path() -> Path:
    return get_config_dir() / "config.json"


def load_config() -> Config:
    """Missing/corrupt/invalid file -> defaults. Never crashes the app."""
    try:
        raw = json.loads(config_path().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError) as exc:
        log.warning("config unreadable (%s); using defaults", exc)
        return Config()
    if not isinstance(raw, dict):
        log.warning("config is not an object; using defaults")
        return Config()
    known = {f.name for f in fields(Config)}
    cfg = Config(**{k: v for k, v in raw.items() if k in known})
    try:
        cfg.validate()
    except ValueError as exc:
        log.warning("config invalid (%s); using defaults", exc)
        return Config()
    return cfg


def save_config(cfg: Config) -> None:
    cfg.validate()
    text = json.dumps(asdict(cfg), indent=2, ensure_ascii=False) + "\n"
    atomic_write_text(config_path(), text)


def keys_path() -> Path:
    return get_config_dir() / "key.txt"


def load_keys() -> dict[str, str]:
    try:
        text = keys_path().read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    keys: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        if name.strip() and value.strip():
            keys[name.strip()] = value.strip()
    return keys


def get_key(name: str) -> str | None:
    return load_keys().get(name)


def _write_keys(keys: dict[str, str]) -> None:
    body = "".join(f"{k}={v}\n" for k, v in sorted(keys.items()))
    atomic_write_text(keys_path(), body, mode=0o600)


def set_key(name: str, value: str) -> None:
    if not name or "=" in name or "\n" in name:
        raise ValueError(f"invalid key name: {name!r}")
    value = normalize_key(value)
    if not value or "\n" in value or "\r" in value:
        raise ValueError("key value must be a non-empty single line")
    keys = load_keys()
    keys[name] = value
    _write_keys(keys)


def remove_key(name: str) -> bool:
    """Delete a stored key. Returns False when there was nothing to remove."""
    keys = load_keys()
    if name not in keys:
        return False
    del keys[name]
    _write_keys(keys)
    return True


def normalize_key(value: str) -> str:
    """Strip whitespace and accidental surrounding quotes from a pasted key."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in (chr(34), chr(39)):
        value = value[1:-1].strip()
    return value


def validate_key(name: str, value: str) -> str | None:
    """Return an error message, or None when the key looks valid."""
    value = normalize_key(value)
    if not value or any(ch.isspace() for ch in value):
        return "Key must be non-empty and contain no whitespace."
    if name == "github" and not value.startswith(_GITHUB_PREFIXES):
        return "GitHub token must start with ghp_ or github_pat_."
    if name != "github" and len(value) < 8:
        return "API key looks too short (minimum 8 characters)."
    return None


def ensure_key(name: str, label: str, *, interactive: bool | None = None) -> str | None:
    """Stored key, or inline masked prompt + store. None = declined/unavailable.

    interactive=None -> autodetect TTY. Never asks the user to edit files.
    """
    existing = get_key(name)
    if existing:
        return existing
    if interactive is None:
        interactive = sys.stdin.isatty()
    if not interactive:
        return None
    print(f"{label}: API key required. Paste it (hidden input), or press Enter to skip.")
    while True:
        try:
            value = getpass.getpass("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if not value:
            return None
        error = validate_key(name, value)
        if error is None:
            set_key(name, value)
            return value
        print(error)
