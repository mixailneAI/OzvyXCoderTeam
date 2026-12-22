"""Commands the user can run to verify a finished project."""

from __future__ import annotations

from pathlib import Path

from executors.runners import detect_language

_RUNNERS = {"python": "python3", "javascript": "node"}


def is_test(rel: str) -> bool:
    stem = Path(rel).stem.lower()
    return stem.startswith("test") or stem.endswith("_test") or stem.endswith(".test")


def commands(path: Path, files: list[str]) -> list[str]:
    """cd plus run/test commands; compiled languages get cd only (honest)."""
    runner = _RUNNERS.get(detect_language(files))
    lines = [f"cd {path}"]
    if runner is None:
        return lines
    main = [rel for rel in files if not is_test(rel)]
    if main:
        lines.append(f"{runner} {main[0]}")
    lines.extend(f"{runner} {rel}" for rel in files if is_test(rel))
    return lines
