"""Full-screen installer: dependencies from pyproject, launcher, PATH.

rich is bootstrapped by install.sh before this runs. Without rich or a TTY the
installer degrades to plain lines and still does the same work.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from core.platform import os_kind

APP_NAME = "OzvyXCoderTeam"


@dataclass
class Step:
    key: str
    title: str
    status: str = "pending"
    detail: str = ""


def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


def dependencies(repo: Path) -> list[str]:
    data = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    return list(data["project"]["dependencies"])


def dev_dependencies(repo: Path) -> list[str]:
    """Optional dev extras: pytest/ruff. Installed only with --dev."""
    data = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    extras = data["project"].get("optional-dependencies", {})
    return list(extras.get("dev", []))


def bin_dir() -> Path:
    kind = os_kind()
    if kind == "termux":
        prefix = os.environ.get("PREFIX", "")
        if prefix:
            return Path(prefix) / "bin"
    if kind == "windows":
        return Path.home() / "bin"
    return Path.home() / ".local" / "bin"


def launcher_text(repo: Path) -> str:
    if os_kind() == "windows":
        python = repo / ".venv" / "Scripts" / "python.exe"
        return f'@echo off\r\n"{python}" "{repo / "main.py"}" %*\r\n'
    python = repo / ".venv" / "bin" / "python"
    return f'#!/usr/bin/env bash\nexec "{python}" "{repo / "main.py"}" "$@"\n'


def launcher_path() -> Path:
    name = "ozvyxcoder.cmd" if os_kind() == "windows" else "ozvyxcoder"
    return bin_dir() / name


def write_launcher(repo: Path) -> Path:
    target = launcher_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(launcher_text(repo), encoding="utf-8")
    if os_kind() != "windows":
        target.chmod(0o755)
    return target


def path_line(directory: Path) -> str:
    return f'export PATH="{directory}:$PATH" # ozvyxcoder PATH'


def ensure_path(directory: Path) -> str:
    if str(directory) in os.environ.get("PATH", "").split(os.pathsep):
        return "already in PATH"
    kind = os_kind()
    if kind == "windows":
        return "handled by install.ps1"
    if kind == "termux":
        return f"add {directory} to PATH"
    shell = os.environ.get("SHELL", "")
    rc = Path.home() / (".zshrc" if shell.endswith("zsh") else ".bashrc")
    line = path_line(directory)
    existing = rc.read_text(encoding="utf-8") if rc.exists() else ""
    if line in existing:
        return f"already in {rc.name}"
    with rc.open("a", encoding="utf-8") as handle:
        handle.write("\n" + line + "\n")
    return f"added to {rc.name}"


def run_stream(command: list[str], cwd: Path, on_line: Callable[[str], None]) -> bool:
    proc = subprocess.Popen(
        command, cwd=str(cwd), shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        on_line(line.rstrip())
    proc.wait()
    return proc.returncode == 0


def install_dependencies(repo: Path, on_line: Callable[[str], None],
                         dev: bool = False) -> bool:
    packages = dependencies(repo)
    if dev:
        packages += dev_dependencies(repo)
    if not packages:
        return True
    return run_stream([sys.executable, "-m", "pip", "install", "--upgrade", *packages],
                      repo, on_line)


class InstallerUI:
    """Full-screen panel view; plain lines when console is None."""

    def __init__(self, steps: list[Step], *, console: object | None = None) -> None:
        self.steps = steps
        self.console = console
        self.plain = console is None
        self.log: deque[str] = deque(maxlen=8)
        self._live = None

    def __enter__(self) -> InstallerUI:
        if not self.plain:
            from rich.live import Live

            self._live = Live(self.render(), console=self.console,
                              refresh_per_second=4, screen=True)
            self._live.start()
        return self

    def __exit__(self, *exc_info: object) -> bool:
        if self._live is not None:
            self._live.stop()
            self._live = None
        return False

    def set(self, key: str, status: str, detail: str = "") -> None:
        for step in self.steps:
            if step.key == key:
                step.status = status
                step.detail = detail
                break
        if self.plain:
            print(f"[{status}] {key}: {detail}")
        elif self._live is not None:
            self._live.update(self.render())

    def note(self, line: str) -> None:
        self.log.append(line)
        if self.plain:
            print(line)
        elif self._live is not None:
            self._live.update(self.render())

    def render(self):
        from rich.console import Group
        from rich.markup import escape
        from rich.panel import Panel
        from rich.table import Table

        marks = {"pending": "...", "running": ">>>", "ok": "OK", "fail": "FAIL"}
        colors = {"pending": "bright_black", "running": "cyan",
                  "ok": "bold green", "fail": "bold red"}
        table = Table(expand=True)
        table.add_column("step")
        table.add_column("status")
        table.add_column("detail")
        for step in self.steps:
            table.add_row(escape(step.title),
                          f"[{colors[step.status]}]{marks[step.status]}[/]",
                          escape(step.detail))
        body = "\n".join(escape(line) for line in self.log) or "waiting..."
        return Group(
            Panel(f"[bold cyan]{APP_NAME}[/] — installer", border_style="cyan"),
            table,
            Panel(body, title="log", border_style="bright_black"),
        )


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    repo = repo_root()
    steps = [Step("deps", "Dependencies (pyproject.toml)"),
             Step("launcher", "Launcher"),
             Step("path", "PATH")]
    console = None
    if "--plain" not in args and sys.stdout.isatty():
        try:
            from rich.console import Console

            console = Console()
        except ImportError:
            console = None
    failed = False
    with InstallerUI(steps, console=console) as ui:
        ui.set("deps", "running", "pip install")
        ok = install_dependencies(repo, ui.note, dev="--dev" in args)
        ui.set("deps", "ok" if ok else "fail", "")
        if ok:
            ui.set("launcher", "running", "")
            target = write_launcher(repo)
            ui.set("launcher", "ok", str(target))
            ui.set("path", "running", "")
            ui.set("path", "ok", ensure_path(target.parent))
        else:
            failed = True
    if failed:
        print("installation failed: dependencies did not install")
        return 1
    print(f"{APP_NAME} installed. Run: ozvyxcoder")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
