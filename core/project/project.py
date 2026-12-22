"""User project inside the workspace; _safe_path blocks traversal (spec 14.3)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.secrets import find_secrets
from core.workspace import workspace
from utils.helpers import atomic_write_text


@dataclass
class Project:
    name: str
    path: Path

    @classmethod
    def create(cls, name: str) -> Project:
        return cls(name, workspace.create(name))

    @classmethod
    def open(cls, name: str) -> Project:
        path = workspace.project_dir(name)
        if not path.is_dir():
            raise FileNotFoundError(f"project not found: {name}")
        return cls(name, path)

    def _safe_path(self, rel_path: str) -> Path:
        root = self.path.resolve()
        candidate = (root / rel_path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError:
            raise ValueError(f"path escapes project: {rel_path!r}") from None
        return candidate

    def safe_path(self, rel_path: str) -> Path:
        """Public accessor for executors; same traversal guard as _safe_path."""
        return self._safe_path(rel_path)

    def write_file(self, rel_path: str, content: str) -> Path:
        target = self._safe_path(rel_path)
        if target == self.path.resolve():
            raise ValueError("rel_path must name a file inside the project")
        if find_secrets(content):
            raise ValueError(f"refusing to write secret-like content to {rel_path}")
        atomic_write_text(target, content)
        return target

    def read_file(self, rel_path: str) -> str:
        return self._safe_path(rel_path).read_text(encoding="utf-8")

    def list_files(self) -> list[str]:
        root = self.path.resolve()
        files = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.is_symlink():
                continue
            rel = path.relative_to(root)
            if ".git" in rel.parts or ".ozvyx-build" in rel.parts:
                continue
            files.append(rel.as_posix())
        return files
