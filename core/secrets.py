"""Secret hygiene: known keys are redacted, secret-like content never reaches disk."""

from __future__ import annotations

import os
import re
from pathlib import Path

from core import config as cfgmod

REDACTED = "***"
MIN_SECRET_LEN = 8

_SECRET_NAMES = {
    "key.txt", "keys.txt", ".env", ".netrc", ".git-credentials",
    "id_rsa", "id_ed25519", "credentials.json",
    "secrets.json", "secrets.yaml", "secrets.yml", "secrets.toml",
}
_SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx"}

_SKIP_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
              ".ozvyx-build", "node_modules", "dist", "build"}

_PATTERNS = (
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("github-pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")),
    ("google-key", re.compile(r"\bAIza[A-Za-z0-9_\-]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{20,}\b")),
    ("aws-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)


def is_secret_file(rel: str) -> bool:
    name = Path(rel).name.lower()
    if name in _SECRET_NAMES or name.startswith(".env."):
        return True
    return Path(name).suffix in _SECRET_SUFFIXES


def known_secrets() -> list[str]:
    """Stored keys plus *_API_KEY / *_TOKEN environment values; longest first."""
    values = [value for value in cfgmod.load_keys().values() if len(value) >= MIN_SECRET_LEN]
    for name, value in os.environ.items():
        if name.endswith(("_API_KEY", "_TOKEN")) and len(value) >= MIN_SECRET_LEN:
            values.append(value)
    return sorted(set(values), key=len, reverse=True)


def redact_text(text: str, secrets: list[str] | None = None) -> str:
    for secret in known_secrets() if secrets is None else secrets:
        text = text.replace(secret, REDACTED)
    for _, pattern in _PATTERNS:
        text = pattern.sub(REDACTED, text)
    return text


def find_secrets(text: str) -> list[str]:
    """Labels of detected secret kinds; never the secret values themselves."""
    labels = [label for label, pattern in _PATTERNS if pattern.search(text)]
    if any(secret in text for secret in known_secrets()):
        labels.append("stored-key")
    return labels


def _files(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        rel = path.relative_to(root)
        if any(part in _SKIP_DIRS for part in rel.parts):
            continue
        yield path, rel.as_posix()


def scan_tree(root: Path) -> list[str]:
    leaks: list[str] = []
    for path, rel in _files(root):
        if is_secret_file(rel):
            leaks.append(rel)
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if find_secrets(text):
            leaks.append(rel)
    return leaks


def scrub_tree(root: Path) -> list[str]:
    secrets = known_secrets()
    changed: list[str] = []
    for path, rel in _files(root):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        clean = redact_text(text, secrets)
        if clean != text:
            path.write_text(clean, encoding="utf-8")
            changed.append(rel)
    return changed
