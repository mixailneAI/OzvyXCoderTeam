import os
import sys

import pytest

from ui import install_view as iv


def test_dependencies_from_pyproject():
    packages = iv.dependencies(iv.repo_root())
    assert any(name.startswith("rich") for name in packages)
    assert any(name.startswith("requests") for name in packages)


def test_launcher_text_posix(monkeypatch, tmp_path):
    monkeypatch.setattr(iv, "os_kind", lambda: "linux")
    text = iv.launcher_text(tmp_path)
    assert text.startswith("#!/usr/bin/env bash")
    assert ".venv" in text
    assert "main.py" in text
    assert '"$@"' in text


def test_launcher_text_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(iv, "os_kind", lambda: "windows")
    text = iv.launcher_text(tmp_path)
    assert text.startswith("@echo off")
    assert "Scripts" in text
    assert "%*" in text


def test_write_launcher_executable(monkeypatch, tmp_path):
    monkeypatch.setattr(iv, "os_kind", lambda: "linux")
    monkeypatch.setattr(iv, "bin_dir", lambda: tmp_path / "bin")
    target = iv.write_launcher(tmp_path)
    assert target.is_file()
    if os.name == "posix":
        assert target.stat().st_mode & 0o111


def test_launcher_name_windows(monkeypatch, tmp_path):
    monkeypatch.setattr(iv, "os_kind", lambda: "windows")
    monkeypatch.setattr(iv, "bin_dir", lambda: tmp_path)
    assert iv.launcher_path().name == "ozvyxcoder.cmd"


def test_ensure_path_already(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    assert iv.ensure_path(tmp_path) == "already in PATH"


def test_ensure_path_appends_rc(home, monkeypatch):
    monkeypatch.setattr(iv, "os_kind", lambda: "linux")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setenv("SHELL", "/bin/bash")
    detail = iv.ensure_path(home / "bin")
    assert "bashrc" in detail
    assert "ozvyxcoder PATH" in (home / ".bashrc").read_text(encoding="utf-8")


def test_ensure_path_idempotent(home, monkeypatch):
    monkeypatch.setattr(iv, "os_kind", lambda: "linux")
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setenv("SHELL", "/bin/bash")
    iv.ensure_path(home / "bin")
    again = iv.ensure_path(home / "bin")
    assert "already" in again


def test_run_stream_success(tmp_path):
    lines = []
    ok = iv.run_stream([sys.executable, "-c", "print('hello')"], tmp_path, lines.append)
    assert ok is True
    assert "hello" in lines


def test_run_stream_failure(tmp_path):
    ok = iv.run_stream([sys.executable, "-c", "raise SystemExit(3)"], tmp_path, lambda _: None)
    assert ok is False


def test_install_dependencies_uses_pyproject(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(iv, "dependencies", lambda repo: ["demo-pkg"])
    monkeypatch.setattr(iv, "run_stream",
                        lambda command, cwd, on_line: seen.append(command) or True)
    assert iv.install_dependencies(tmp_path, lambda _: None) is True
    assert "demo-pkg" in seen[0]
    assert seen[0][:4] == [sys.executable, "-m", "pip", "install"]


def test_install_dependencies_empty(monkeypatch, tmp_path):
    monkeypatch.setattr(iv, "dependencies", lambda repo: [])
    assert iv.install_dependencies(tmp_path, lambda _: None) is True


def test_ui_plain_updates(capsys):
    steps = [iv.Step("deps", "Dependencies")]
    with iv.InstallerUI(steps) as ui:
        ui.set("deps", "running", "pip")
        ui.note("collecting")
        ui.set("deps", "ok")
    out = capsys.readouterr().out
    assert "running" in out
    assert "collecting" in out
    assert steps[0].status == "ok"


def test_ui_render_needs_rich():
    pytest.importorskip("rich")
    from rich.console import Console

    ui = iv.InstallerUI([iv.Step("deps", "Dependencies")], console=Console())
    assert ui.render() is not None


def test_dev_dependencies_present():
    packages = iv.dev_dependencies(iv.repo_root())
    assert any(name.startswith("pytest") for name in packages)
    assert any(name.startswith("ruff") for name in packages)


def test_dev_flag_adds_extras(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(iv, "dependencies", lambda repo: ["demo"])
    monkeypatch.setattr(iv, "dev_dependencies", lambda repo: ["pytest"])
    monkeypatch.setattr(iv, "run_stream",
                        lambda command, cwd, on_line: seen.append(command) or True)
    assert iv.install_dependencies(tmp_path, lambda _: None, dev=True) is True
    assert "pytest" in seen[0]
    seen.clear()
    iv.install_dependencies(tmp_path, lambda _: None)
    assert "pytest" not in seen[0]
