"""Execution policy: forbidden commands and protected paths (spec 14.1).

Process-level isolation (bwrap/restricted) lands in M6. Until then agent code runs
with the user's permissions, which is why `confirm` mode asks before every run.
"""

from __future__ import annotations

from pathlib import Path

from core.platform import get_config_dir
from utils.helpers import repo_root


class PolicyError(RuntimeError):
    """Raised when a command or path violates the execution policy."""


_FORBIDDEN_EXECUTABLES = {"sudo", "su", "mkfs", "dd", "shutdown", "reboot", "halt", "format"}
_FORBIDDEN_FRAGMENTS = ("rm -rf /", ":(){", "chmod -r 777 /", "> /dev/sda")


def protected_paths() -> list[Path]:
    home = Path.home()
    return [
        get_config_dir(),
        home / ".ssh",
        home / ".aws",
        home / ".git-credentials",
        home / ".netrc",
        home / ".config" / "gh",
        repo_root(),
    ]


def check_command(command: list[str]) -> None:
    if not command:
        raise PolicyError("empty command")
    executable = Path(command[0]).name.lower()
    if executable in _FORBIDDEN_EXECUTABLES:
        raise PolicyError(f"forbidden executable: {executable}")
    joined = " ".join(command).lower()
    for fragment in _FORBIDDEN_FRAGMENTS:
        if fragment in joined:
            raise PolicyError(f"forbidden command pattern: {fragment}")


def check_path(path: Path) -> None:
    """Block secrets and the app's own source; skills/ stays readable."""
    resolved = path.resolve()
    for guarded in protected_paths():
        guarded = guarded.resolve()
        if resolved == guarded or resolved.is_relative_to(guarded):
            if resolved.is_relative_to(guarded / "skills"):
                continue
            raise PolicyError(f"protected path: {resolved}")
