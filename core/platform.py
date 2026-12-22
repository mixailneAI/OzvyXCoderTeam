"""Platform detection: OS, shell, terminal, canonical directories, package managers."""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

_TERMUX_PREFIX = "/data/data/com.termux/files/usr"


def is_termux() -> bool:
    """Termux sets TERMUX_VERSION (new builds) and PREFIX inside the app sandbox."""
    return "TERMUX_VERSION" in os.environ or os.environ.get("PREFIX") == _TERMUX_PREFIX


def os_kind() -> str:
    """One of: termux, windows, macos, linux."""
    if is_termux():
        return "termux"
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def get_shell() -> str:
    if os_kind() == "windows":
        return os.environ.get("ComSpec", "cmd.exe")
    return os.environ.get("SHELL", "/bin/sh")


def get_terminal() -> str:
    env = os.environ
    if env.get("WT_SESSION"):
        return "windows-terminal"
    for var, name in (
        ("KITTY_WINDOW_ID", "kitty"),
        ("ALACRITTY_LOG", "alacritty"),
        ("GHOSTTY_RESOURCES_DIR", "ghostty"),
    ):
        if env.get(var):
            return name
    if env.get("TERM_PROGRAM"):
        return env["TERM_PROGRAM"]
    if is_termux():
        return "termux"
    return env.get("TERM", "unknown")


def get_config_dir() -> Path:
    return Path.home() / ".ozvyx"


def get_workspace_dir() -> Path:
    return Path.home() / "ozvyx-workspace"


def get_cache_dir() -> Path:
    xdg = os.environ.get("XDG_CACHE_HOME")
    if xdg:
        return Path(xdg) / "ozvyx"
    kind = os_kind()
    if kind == "windows":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    elif kind == "macos":
        base = Path.home() / "Library" / "Caches"
    else:
        base = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache")))
    return base / "ozvyx"


def get_log_dir() -> Path:
    xdg = os.environ.get("XDG_STATE_HOME")
    if xdg:
        return Path(xdg) / "ozvyx"
    kind = os_kind()
    if kind == "windows":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
    elif kind == "macos":
        base = Path.home() / "Library" / "Logs"
    else:
        base = Path(os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state")))
    return base / "ozvyx"


def get_install_cmd(pkg: str) -> list[str]:
    """Package-manager command for this OS; RuntimeError when none is available."""
    kind = os_kind()
    if kind == "termux":
        return ["pkg", "install", "-y", pkg]
    if kind == "macos":
        return ["brew", "install", pkg]
    if kind == "windows":
        if shutil.which("winget"):
            return ["winget", "install", "--silent", "--accept-package-agreements",
                    "--accept-source-agreements", pkg]
        if shutil.which("choco"):
            return ["choco", "install", "-y", pkg]
        raise RuntimeError("Neither winget nor choco is available.")
    for manager in ("apt-get", "dnf", "pacman"):
        if shutil.which(manager):
            if manager == "pacman":
                return ["pacman", "-S", "--noconfirm", pkg]
            return [manager, "install", "-y", pkg]
    raise RuntimeError("No supported package manager found (apt-get/dnf/pacman).")


@dataclass(frozen=True)
class PlatformInfo:
    os: str
    shell: str
    terminal: str
    width: int
    unicode_ok: bool
    color_ok: bool


def detect() -> PlatformInfo:
    encoding = (sys.stdout.encoding or "").lower()
    return PlatformInfo(
        os=os_kind(),
        shell=get_shell(),
        terminal=get_terminal(),
        width=shutil.get_terminal_size().columns,
        unicode_ok="utf" in encoding,
        color_ok="NO_COLOR" not in os.environ
        and (sys.stdout.isatty() or "FORCE_COLOR" in os.environ),
    )
