import sys

from core import deps


def test_unknown_tool():
    result = deps.ensure_tool("nope")
    assert not result.ok
    assert "unknown tool" in result.report or result.attempts[0].output


def test_python_always_available():
    assert deps.tool_available("python")


def test_already_installed(monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda name: "/usr/bin/" + name)
    result = deps.ensure_tool("rust")
    assert result.ok
    assert result.attempts == []


def test_install_uses_manager(monkeypatch):
    state = {"installed": False}
    monkeypatch.setattr(deps.shutil, "which",
                        lambda name: "/usr/bin/rustc" if state["installed"] else None)
    monkeypatch.setattr(deps, "manager_id", lambda: "pkg")
    monkeypatch.setattr(deps, "get_install_cmd", lambda pkg: ["pkg", "install", "-y", pkg])

    def fake_install(command, timeout=deps.INSTALL_TIMEOUT):
        state["installed"] = True
        return deps.Attempt(command, True, "done")

    monkeypatch.setattr(deps, "run_install", fake_install)
    result = deps.ensure_tool("rust")
    assert result.ok
    assert result.attempts[0].command == ["pkg", "install", "-y", "rust"]


def test_declined(monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda name: None)
    monkeypatch.setattr(deps, "manager_id", lambda: "pkg")
    monkeypatch.setattr(deps, "get_install_cmd", lambda pkg: ["pkg", "install", "-y", pkg])
    result = deps.ensure_tool("rust", confirm=lambda message: False)
    assert not result.ok
    assert "declined" in result.attempts[0].output


def test_no_manager(monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda name: None)
    monkeypatch.setattr(deps, "manager_id", lambda: "")
    result = deps.ensure_tool("rust")
    assert not result.ok


def test_install_failure_reported(monkeypatch):
    monkeypatch.setattr(deps.shutil, "which", lambda name: None)
    monkeypatch.setattr(deps, "manager_id", lambda: "pkg")
    monkeypatch.setattr(deps, "get_install_cmd", lambda pkg: ["pkg", "install", "-y", pkg])
    monkeypatch.setattr(deps, "run_install",
                        lambda command, timeout=deps.INSTALL_TIMEOUT:
                        deps.Attempt(command, False, "network down"))
    result = deps.ensure_tool("rust")
    assert not result.ok
    assert "fail:" in result.report


def test_run_install_success(tmp_path):
    attempt = deps.run_install([sys.executable, "-c", "print('provision-ok')"])
    assert attempt.ok
    assert "provision-ok" in attempt.output


def test_run_install_timeout_kills():
    attempt = deps.run_install([sys.executable, "-c", "import time; time.sleep(30)"], timeout=0.5)
    assert not attempt.ok
    assert "timeout" in attempt.output


def test_python_package_already_importable(tmp_path):
    result = deps.ensure_python_package("json", tmp_path)
    assert result.ok
    assert result.attempts == []


def test_python_package_pip_path(tmp_path, monkeypatch):
    seen = []

    def fake_install(command, timeout=deps.INSTALL_TIMEOUT):
        seen.append(command)
        return deps.Attempt(command, True, "installed")

    monkeypatch.setattr(deps, "_importable", lambda package: bool(seen))
    monkeypatch.setattr(deps, "run_install", fake_install)
    result = deps.ensure_python_package("demopkg", tmp_path)
    assert result.ok
    assert seen[0][:4] == [sys.executable, "-m", "pip", "install"]


def test_python_package_git_fallback(tmp_path, monkeypatch):
    calls = []

    def fake_install(command, timeout=deps.INSTALL_TIMEOUT):
        calls.append(command)
        return deps.Attempt(command, command[0] == "git" or "src-" in command[-1], "")

    monkeypatch.setattr(deps, "_importable", lambda package: len(calls) >= 3)
    monkeypatch.setattr(deps, "run_install", fake_install)
    monkeypatch.setattr(deps.shutil, "which", lambda name: "/usr/bin/git")
    result = deps.ensure_python_package("requests", tmp_path)
    assert result.ok
    assert calls[1][0] == "git"
    assert "src-requests" in calls[2][-1]


def test_status_rows():
    rows = deps.status()
    assert {name for name, _, _ in rows} == set(deps.TOOLS)
