"""Safe execution of agent-generated code: no shell, no stdin, hard timeout."""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from core.deps import Provision, tool_available
from core.sandbox import isolation
from core.sandbox.policy import check_command

DEFAULT_TIMEOUT = 60.0
BUILD_DIR = ".ozvyx-build"

_EXTENSIONS = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp",
    ".rs": "rust", ".go": "go", ".java": "java",
}
_TOOLCHAIN = {
    "python": "python", "javascript": "node", "rust": "rust",
    "c": "clang", "cpp": "clang", "go": "go", "java": "java",
}
_COMPILED = frozenset({"rust", "c", "cpp", "go", "java"})

Provisioner = Callable[[str], Provision]


@dataclass
class RunResult:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    @property
    def output(self) -> str:
        return (self.stdout + self.stderr).strip()


def _text(value: str | bytes | None) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value or ""


def _kill_group(proc: subprocess.Popen) -> None:
    if hasattr(os, "killpg"):
        with contextlib.suppress(OSError):
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    with contextlib.suppress(OSError):
        proc.kill()


def run_command(command: list[str], cwd: Path, timeout: float = DEFAULT_TIMEOUT,
                *, env: dict[str, str] | None = None) -> RunResult:
    """PolicyError propagates; timeout kills the whole process group."""
    check_command(command)
    environment = dict(os.environ, **(env or {}))
    try:
        proc = subprocess.Popen(
            command, cwd=str(cwd), shell=False, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=environment, start_new_session=True,
        )
    except OSError as exc:
        return RunResult(command, -1, "", str(exc))
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        out, err = proc.communicate()
        return RunResult(command, -1, _text(out), _text(err), timed_out=True)
    return RunResult(command, proc.returncode, _text(out), _text(err))


def detect_language(paths: list[str]) -> str:
    for name in paths:
        language = _EXTENSIONS.get(Path(name).suffix.lower())
        if language:
            return language
    return "unknown"


def toolchain_for(language: str) -> str:
    return _TOOLCHAIN.get(language, "")


def interpreter_for(language: str) -> list[str] | None:
    if language == "python":
        return [sys.executable]
    if language == "javascript":
        return ["node"] if shutil.which("node") else None
    return None


def _execute(command: list[str], cwd: Path, timeout: float, mode: str) -> RunResult:
    wrapped, env, _ = isolation.prepare(command, cwd, mode)
    return run_command(wrapped, cwd, timeout, env=env)


def _is_test_source(path: Path) -> bool:
    name = path.name.lower()
    return (
        name.startswith("test_")
        or name.endswith("_test.c")
        or name.endswith("_test.cpp")
        or name.endswith("_test.cc")
    )


def _companion_sources(path: Path, cwd: Path, language: str) -> list[Path]:
    """Link test driver with sibling library sources (calc.c + test_calc.c)."""
    if language not in ("c", "cpp"):
        return [path]
    compile_exts = {".c"} if language == "c" else {".cpp", ".cc", ".cxx"}
    sources = [path]
    if not _is_test_source(path):
        return sources
    for sibling in sorted(cwd.iterdir()):
        if not sibling.is_file():
            continue
        if sibling.resolve() == path.resolve():
            continue
        if sibling.suffix.lower() not in compile_exts:
            continue
        if _is_test_source(sibling):
            continue
        sources.append(sibling)
    return sources


def _build_command(path: Path, language: str, build: Path,
                   cwd: Path | None = None) -> list[str]:
    binary = build / path.stem
    if language == "rust":
        return ["rustc", str(path), "-o", str(binary)]
    if language == "c":
        srcs = _companion_sources(path, cwd or path.parent, "c")
        return ["clang", "-O0", "-o", str(binary), *[str(s) for s in srcs]]
    if language == "cpp":
        srcs = _companion_sources(path, cwd or path.parent, "cpp")
        return ["clang++", "-O0", "-o", str(binary), *[str(s) for s in srcs]]
    if language == "go":
        return ["go", "build", "-o", str(binary), str(path)]
    return ["javac", "-d", str(build), str(path)]


def _run_compiled(path: Path, language: str, cwd: Path, timeout: float,
                  mode: str) -> RunResult:
    build = cwd / BUILD_DIR
    build.mkdir(parents=True, exist_ok=True)
    compiled = _execute(
        _build_command(path, language, build, cwd=cwd), cwd, timeout, mode)
    if not compiled.ok:
        return compiled
    if language == "java":
        return _execute(["java", "-cp", str(build), path.stem], cwd, timeout, mode)
    return _execute([str(build / path.stem)], cwd, timeout, mode)


def run_file(path: Path, language: str, cwd: Path, timeout: float = DEFAULT_TIMEOUT,
             *, provision: Provisioner | None = None,
             sandbox: str = "restricted") -> RunResult | None:
    """None means the language is unsupported; missing toolchains are reported."""
    tool = toolchain_for(language)
    if not tool:
        return None
    if not tool_available(tool):
        if provision is None:
            return RunResult([], -1, "", f"toolchain '{tool}' missing; run /deps install {tool}")
        result = provision(tool)
        if not result.ok:
            return RunResult([], -1, "", f"toolchain '{tool}' unavailable:\n{result.report}")
    if language in _COMPILED:
        return _run_compiled(path, language, cwd, timeout, sandbox)
    prefix = interpreter_for(language)
    if prefix is None:
        return RunResult([], -1, "", f"interpreter for '{language}' not found")
    return _execute([*prefix, str(path)], cwd, timeout, sandbox)
