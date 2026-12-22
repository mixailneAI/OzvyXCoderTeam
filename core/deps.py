"""Toolchain and Python-package provisioning: platform strategies, hard timeouts.

Provider APIs need no local SDK (requests only). What may need installing is the
toolchain for the language the agent chose, or a package the generated code imports.
"""

from __future__ import annotations

import contextlib
import importlib.util
import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from core.platform import get_install_cmd, os_kind
from core.sandbox.policy import check_command

INSTALL_TIMEOUT = 120.0
PIP_TIMEOUT = 15.0


@dataclass(frozen=True)
class Tool:
    name: str
    binaries: tuple[str, ...]
    package: str
    overrides: dict[str, str] = field(default_factory=dict)


TOOLS: dict[str, Tool] = {
    "python": Tool("python", ("python3",), "python",
                   {"apt-get": "python3", "dnf": "python3", "brew": "python3",
                    "winget": "Python.Python.3.12"}),
    "node": Tool("node", ("node",), "nodejs",
                 {"brew": "node", "winget": "OpenJS.NodeJS"}),
    "rust": Tool("rust", ("rustc",), "rust",
                 {"apt-get": "rustc", "winget": "Rustlang.Rustup"}),
    "clang": Tool("clang", ("clang",), "clang",
                  {"brew": "llvm", "winget": "LLVM.LLVM"}),
    "go": Tool("go", ("go",), "golang",
               {"apt-get": "golang-go", "brew": "go", "pacman": "go", "winget": "GoLang.Go"}),
    "java": Tool("java", ("javac", "java"), "openjdk-17",
                 {"apt-get": "default-jdk", "dnf": "java-17-openjdk-devel",
                  "pacman": "jdk-openjdk", "brew": "openjdk",
                  "winget": "Microsoft.OpenJDK.17"}),
}

_GIT_FALLBACK = {
    "requests": "https://github.com/psf/requests.git",
    "rich": "https://github.com/Textualize/rich.git",
    "prompt_toolkit": "https://github.com/prompt-toolkit/python-prompt-toolkit.git",
}


@dataclass
class Attempt:
    command: list[str]
    ok: bool
    output: str


@dataclass
class Provision:
    target: str
    ok: bool
    attempts: list[Attempt] = field(default_factory=list)

    @property
    def report(self) -> str:
        if not self.attempts:
            return "already available" if self.ok else "nothing attempted"
        return "\n".join(
            f"{'ok' if item.ok else 'fail'}: {' '.join(item.command) or '(no command)'}"
            for item in self.attempts
        )


def manager_id() -> str:
    """Package manager executable for this machine ('' when none)."""
    try:
        return get_install_cmd("probe")[0]
    except RuntimeError:
        return ""


def tool_available(name: str) -> bool:
    if name == "python":
        return True
    tool = TOOLS.get(name)
    if tool is None:
        return False
    return all(bool(shutil.which(binary)) for binary in tool.binaries)


def _kill(proc: subprocess.Popen) -> None:
    if hasattr(os, "killpg"):
        with contextlib.suppress(OSError):
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    with contextlib.suppress(OSError):
        proc.kill()


def run_install(command: list[str], timeout: float = INSTALL_TIMEOUT) -> Attempt:
    """One install attempt. Kills the whole process group on timeout."""
    check_command(command)
    try:
        proc = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
    except OSError as exc:
        return Attempt(command, False, str(exc))
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill(proc)
        output, _ = proc.communicate()
        return Attempt(command, False, f"{output or ''}\ntimeout after {timeout:.0f}s")
    return Attempt(command, proc.returncode == 0, output or "")


def _approved(confirm: Callable[[str], bool] | None, command: list[str], target: str) -> bool:
    if confirm is None:
        return True
    return confirm(f"Install {target} via '{' '.join(command)}'? [y/n]")


def ensure_tool(name: str, *, confirm: Callable[[str], bool] | None = None,
                timeout: float = INSTALL_TIMEOUT) -> Provision:
    """Install a language toolchain via the platform package manager."""
    tool = TOOLS.get(name)
    if tool is None:
        return Provision(name, False, [Attempt([], False, f"unknown tool: {name}")])
    if tool_available(name):
        return Provision(name, True)
    manager = manager_id()
    package = tool.overrides.get(manager, tool.package)
    if not manager or not package:
        return Provision(name, False, [Attempt([], False, "no package manager available")])
    command = get_install_cmd(package)
    if not _approved(confirm, command, name):
        return Provision(name, False, [Attempt(command, False, "declined by user")])
    attempt = run_install(command, timeout)
    return Provision(name, attempt.ok and tool_available(name), [attempt])


def _importable(package: str) -> bool:
    try:
        return importlib.util.find_spec(package) is not None
    except (ImportError, ValueError):
        return False


def ensure_python_package(package: str, workdir: Path, *,
                          confirm: Callable[[str], bool] | None = None,
                          timeout: float = INSTALL_TIMEOUT) -> Provision:
    """pip first; git clone + local pip only for known pure-python packages."""
    if _importable(package):
        return Provision(package, True)
    attempts: list[Attempt] = []
    pip = [sys.executable, "-m", "pip", "install", "--timeout", f"{PIP_TIMEOUT:.0f}",
           "--retries", "1", package]
    if not _approved(confirm, pip, package):
        return Provision(package, False, [Attempt(pip, False, "declined by user")])
    attempt = run_install(pip, timeout)
    attempts.append(attempt)
    if attempt.ok and _importable(package):
        return Provision(package, True, attempts)
    url = _GIT_FALLBACK.get(package)
    if url and shutil.which("git"):
        target = workdir / f"src-{package}"
        clone = run_install(["git", "clone", "--depth", "1", url, str(target)], timeout)
        attempts.append(clone)
        if clone.ok:
            build = run_install([sys.executable, "-m", "pip", "install", str(target)], timeout)
            attempts.append(build)
            if build.ok and _importable(package):
                return Provision(package, True, attempts)
    return Provision(package, False, attempts)


def status() -> list[tuple[str, bool, str]]:
    """(tool, available, install package for this machine)."""
    manager = manager_id()
    rows = []
    for name, tool in sorted(TOOLS.items()):
        rows.append((name, tool_available(name), tool.overrides.get(manager, tool.package)))
    return rows


def platform_label() -> str:
    return f"{os_kind()}/{manager_id() or 'no-manager'}"
