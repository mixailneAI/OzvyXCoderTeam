"""Append-only development journal (allcode.md). See prompt sections 0.1 / 17.

CLI:
  python3 scripts/journal.py init
  python3 scripts/journal.py add <path> --role "..." [--deps ...] [--exports ...] [--reason ...]
  python3 scripts/journal.py check
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JOURNAL_NAME = "allcode.md"
HEADER = (
    "# OzvyXCoderTeam — журнал разработки (allcode.md)\n\n"
    "Этот файл — внешняя память ИИ-разработчика. В `.gitignore`, не коммитится.\n"
    "Формат: см. §0.1 промпта.\n"
)
_BT = "`" * 3
_LANG = {
    ".py": "python", ".sh": "bash", ".ps1": "powershell", ".toml": "toml",
    ".md": "markdown", ".json": "json", ".yml": "yaml", ".yaml": "yaml",
    ".cmd": "bat", ".txt": "text",
}
_EXCLUDE_DIRS = {".git", ".venv", "__pycache__", ".pytest_cache", ".ruff_cache",
                 "dist", "build", ".idea", ".vscode"}


def _journal() -> Path:
    return ROOT / JOURNAL_NAME


def _guard():
    """Secret guard; repo root must be importable when run as a script."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from core import secrets as guard
    return guard


def init() -> None:
    path = _journal()
    if not path.exists():
        path.write_text(HEADER, encoding="utf-8")


def _fence(text: str) -> str:
    """Outer fence must be longer than any backtick fence inside the content."""
    longest = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith(_BT):
            longest = max(longest, len(stripped) - len(stripped.lstrip("`")))
    return "`" * max(3, longest + 1)


def _versions(text: str, rel: str) -> int:
    return len(re.findall(rf"^## {re.escape(rel)}(?: \(v\d+\))?$", text, flags=re.M))


def add(rel: str, role: str, deps: str = "", exports: str = "", reason: str = "") -> None:
    rel = Path(rel).as_posix()
    if rel == JOURNAL_NAME or rel.startswith("/") or ".." in rel:
        raise ValueError(f"refusing to journal {rel!r}")
    if _guard().is_secret_file(rel):
        raise ValueError(f"refusing to journal secret file {rel!r}")
    file = ROOT / rel
    if not file.is_file():
        raise FileNotFoundError(file)
    init()
    journal = _journal()
    existing = journal.read_text(encoding="utf-8")
    stamp = datetime.now().astimezone().isoformat(timespec="seconds")
    version = _versions(existing, rel) + 1
    raw = file.read_bytes()
    head = f"---\n\n## {rel}" + (f" (v{version})" if version > 1 else "") + "\n"
    if version == 1:
        head += f"**Создан:** {stamp}\n**Роль:** {role}\n"
        head += f"**Зависит от:** {deps or '—'}\n**Экспортирует:** {exports or '—'}\n"
    else:
        head += f"**Обновлён:** {stamp}\n**Причина:** {reason or 'обновление'}\n"
    try:
        content = raw.decode("utf-8")
        binary = "\x00" in content
    except UnicodeDecodeError:
        content, binary = "", True
    if binary:
        digest = hashlib.sha256(raw).hexdigest()
        block = head + f"**Бинарный:** {len(raw)} bytes, sha256={digest}\n"
    else:
        content = _guard().redact_text(content)
        lang = _LANG.get(file.suffix, "text")
        fence = _fence(content)
        if not content.endswith("\n"):
            content += "\n"
        block = head + f"\n{fence}{lang}\n{content}{fence}\n"
    with journal.open("a", encoding="utf-8") as stream:
        stream.write("\n" + block)


def check() -> list[str]:
    """Repo files missing from the journal (excluding VCS/venv/caches/journal)."""
    init()
    text = _journal().read_text(encoding="utf-8")
    journaled = set(re.findall(r"^## (\S+)(?: \(v\d+\))?$", text, flags=re.M))
    missing = []
    guard = _guard()
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if any(part in _EXCLUDE_DIRS or part.endswith(".egg-info") for part in rel.parts):
            continue
        if rel.name in (JOURNAL_NAME, ".coverage") or path.suffix == ".pyc":
            continue
        if guard.is_secret_file(rel.as_posix()):
            continue
        if rel.as_posix() not in journaled:
            missing.append(rel.as_posix())
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description="allcode.md maintenance")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    add_p = sub.add_parser("add")
    add_p.add_argument("path")
    add_p.add_argument("--role", required=True)
    add_p.add_argument("--deps", default="")
    add_p.add_argument("--exports", default="")
    add_p.add_argument("--reason", default="")
    sub.add_parser("check")
    args = parser.parse_args()
    if args.cmd == "init":
        init()
    elif args.cmd == "add":
        add(args.path, args.role, args.deps, args.exports, args.reason)
    else:
        missing = check()
        for rel in missing:
            print(f"not journaled: {rel}")
        print(f"{len(missing)} file(s) missing from {JOURNAL_NAME}")
        return 1 if missing else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
