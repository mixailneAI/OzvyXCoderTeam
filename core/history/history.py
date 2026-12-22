"""Append-only task history (JSONL) in the state dir; corrupt lines are skipped."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from core.platform import get_log_dir


@dataclass(frozen=True)
class HistoryEntry:
    ts: str
    task: str
    project: str = ""
    status: str = "ok"
    detail: str = ""


def history_path() -> Path:
    return get_log_dir() / "history.jsonl"


def append(task: str, project: str = "", status: str = "ok", detail: str = "") -> HistoryEntry:
    entry = HistoryEntry(
        ts=datetime.now().astimezone().isoformat(timespec="seconds"),
        task=task, project=project, status=status, detail=detail,
    )
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
    return entry


def load(limit: int | None = None) -> list[HistoryEntry]:
    try:
        lines = history_path().read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    entries: list[HistoryEntry] = []
    for line in lines:
        try:
            raw = json.loads(line)
        except ValueError:
            continue
        if not isinstance(raw, dict) or "ts" not in raw or "task" not in raw:
            continue
        entries.append(HistoryEntry(
            ts=str(raw["ts"]), task=str(raw["task"]),
            project=str(raw.get("project", "")), status=str(raw.get("status", "ok")),
            detail=str(raw.get("detail", "")),
        ))
    return entries[-limit:] if limit else entries
