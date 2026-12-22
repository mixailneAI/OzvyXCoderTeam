"""Zip export: excludes .git, build output, credential files and symlinks."""

from __future__ import annotations

import zipfile
from pathlib import Path

from core.secrets import is_secret_file


def export_zip(src: Path, dest: Path) -> Path:
    src = src.resolve()
    if not src.is_dir():
        raise ValueError(f"not a directory: {src}")
    dest = dest.resolve()
    if dest.is_relative_to(src):
        raise ValueError("destination must be outside the project")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(src.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(src)
            if ".git" in rel.parts or ".ozvyx-build" in rel.parts:
                continue
            if is_secret_file(rel.as_posix()):
                continue
            archive.write(path, arcname=(Path(src.name) / rel).as_posix())
    return dest
