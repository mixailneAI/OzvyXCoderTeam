"""~/ozvyx-workspace/: root for user projects (agents never touch the app repo)."""

from __future__ import annotations

import shutil
from pathlib import Path

from core.platform import get_workspace_dir

_BAD_CHARS = set('/\\<>:"|?*') | {chr(i) for i in range(32)}


def workspace_root() -> Path:
    return get_workspace_dir()


def validate_name(name: str) -> None:
    """Single safe path component; rejects traversal and OS-hostile characters."""
    if (
        not name
        or name in (".", "..")
        or name != name.strip()
        or name.endswith(".")
        or len(name) > 100
        or any(ch in _BAD_CHARS for ch in name)
    ):
        raise ValueError(f"invalid project name: {name!r}")


def list_projects() -> list[str]:
    root = workspace_root()
    if not root.is_dir():
        return []
    return sorted(path.name for path in root.iterdir() if path.is_dir())


def project_dir(name: str) -> Path:
    validate_name(name)
    return workspace_root() / name


def create(name: str) -> Path:
    path = project_dir(name)
    path.mkdir(parents=True, exist_ok=True)
    return path


def delete(name: str) -> None:
    path = project_dir(name)
    if not path.is_dir():
        raise FileNotFoundError(f"project not found: {name}")
    shutil.rmtree(path)
