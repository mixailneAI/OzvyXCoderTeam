"""Execution isolation: what can actually be enforced on this device.

bwrap (Linux with user namespaces) is a real boundary and is opt-in.
Everywhere else — Termux, Windows, plain Linux — "restricted" mode applies:
scrubbed environment, scratch HOME/XDG, no global git config. That defeats
~-based credential reads but is NOT a boundary against absolute paths.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from core.platform import get_cache_dir, os_kind

MODES = ("restricted", "bwrap")
_SECRET_ENV_NAMES = {"GITHUB_TOKEN", "GH_TOKEN", "AWS_SECRET_ACCESS_KEY"}
_SECRET_ENV_SUFFIXES = ("_TOKEN", "_API_KEY", "_SECRET", "_PASSWORD")

_probe: bool | None = None


@dataclass(frozen=True)
class Isolation:
    mode: str
    detail: str


def reset_cache() -> None:
    global _probe
    _probe = None


def _probe_bwrap() -> bool:
    if os_kind() != "linux" or shutil.which("bwrap") is None:
        return False
    try:
        done = subprocess.run(
            ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "true"],
            capture_output=True, timeout=10, stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def bwrap_available() -> bool:
    global _probe
    if _probe is None:
        _probe = _probe_bwrap()
    return _probe


def scratch_home(project: Path) -> Path:
    home = get_cache_dir() / "sandbox" / project.name
    (home / "tmp").mkdir(parents=True, exist_ok=True)
    return home


def clean_env(home: Path) -> dict[str, str]:
    env = {
        key: value for key, value in os.environ.items()
        if key not in _SECRET_ENV_NAMES and not key.endswith(_SECRET_ENV_SUFFIXES)
    }
    # Preserve the Rustup toolchain while keeping the sandbox HOME isolated.
    rustup_home = os.environ.get("RUSTUP_HOME")
    if rustup_home:
        env["RUSTUP_HOME"] = rustup_home
    else:
        default_rustup_home = Path.home() / ".rustup"
        if default_rustup_home.is_dir():
            env["RUSTUP_HOME"] = str(default_rustup_home)

    env.update({
        "HOME": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "XDG_STATE_HOME": str(home / ".state"),
        "XDG_DATA_HOME": str(home / ".local" / "share"),
        "TMPDIR": str(home / "tmp"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_TERMINAL_PROMPT": "0",
    })
    return env


def _bwrap_command(command: list[str], project: Path, home: Path) -> list[str]:
    runtime = Path(sys.executable).resolve().parents[1]
    return [
        "bwrap",
        "--ro-bind", "/", "/",
        "--ro-bind", str(runtime), str(runtime),
        "--bind", str(project), str(project),
        "--tmpfs", str(Path.home()),
        "--bind", str(home), str(home),
        "--dev", "/dev", "--proc", "/proc",
        "--unshare-pid", "--unshare-ipc", "--unshare-uts", "--die-with-parent",
        "--chdir", str(project),
        *command,
    ]


def prepare(command: list[str], project: Path, mode: str = "restricted") -> tuple[
        list[str], dict[str, str], Isolation]:
    """Wrap a command and build its environment for the requested isolation mode."""
    home = scratch_home(project)
    env = clean_env(home)
    if mode == "bwrap" and bwrap_available():
        return (_bwrap_command(command, project, home), env,
                Isolation("bwrap", "namespaces, real home hidden"))
    return (command, env,
            Isolation("restricted", "env scrubbed, scratch HOME; not a hard boundary"))


def describe(mode: str = "restricted") -> list[str]:
    available = bwrap_available()
    lines = [
        f"platform: {os_kind()}",
        f"requested mode: {mode}",
        f"bwrap: {'available' if available else 'unavailable'}",
        "restricted: HOME/XDG redirected to scratch, *_TOKEN/*_API_KEY removed,",
        "            global git config disabled, timeout kills the process group",
        "limit: absolute paths to real credentials are NOT blocked by restricted",
    ]
    if mode == "bwrap" and not available:
        lines.append("bwrap requested but unavailable — falling back to restricted")
    return lines
