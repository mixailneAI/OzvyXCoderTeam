import sys

import pytest

from core import platform


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for var in ("TERMUX_VERSION", "PREFIX", "WT_SESSION", "KITTY_WINDOW_ID",
                "ALACRITTY_LOG", "GHOSTTY_RESOURCES_DIR", "TERM_PROGRAM", "TERM"):
        monkeypatch.delenv(var, raising=False)


@pytest.mark.parametrize(("env", "plat", "expected"), [
    ({"TERMUX_VERSION": "0.118"}, "linux", "termux"),
    ({"PREFIX": "/data/data/com.termux/files/usr"}, "linux", "termux"),
    ({}, "win32", "windows"),
    ({}, "darwin", "macos"),
    ({}, "linux", "linux"),
])
def test_os_kind(monkeypatch, env, plat, expected):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(sys, "platform", plat)
    assert platform.os_kind() == expected


def test_dirs_under_home(home):
    assert platform.get_config_dir() == home / ".ozvyx"
    assert platform.get_workspace_dir() == home / "ozvyx-workspace"


def test_xdg_dirs_respected(home, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(home / "cache"))
    monkeypatch.setenv("XDG_STATE_HOME", str(home / "state"))
    assert platform.get_cache_dir() == home / "cache" / "ozvyx"
    assert platform.get_log_dir() == home / "state" / "ozvyx"


def test_windows_dirs(home, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(home / "AppData"))
    assert platform.get_cache_dir() == home / "AppData" / "ozvyx"
    assert platform.get_log_dir() == home / "AppData" / "ozvyx"


def test_install_cmd_termux(monkeypatch):
    monkeypatch.setenv("TERMUX_VERSION", "0.118")
    assert platform.get_install_cmd("git") == ["pkg", "install", "-y", "git"]


def test_install_cmd_linux_apt(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform.shutil, "which",
                        lambda name: "/usr/bin/apt-get" if name == "apt-get" else None)
    assert platform.get_install_cmd("git") == ["apt-get", "install", "-y", "git"]


def test_install_cmd_linux_none(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError):
        platform.get_install_cmd("git")


def test_terminal_windows_terminal(monkeypatch):
    monkeypatch.setenv("WT_SESSION", "x")
    assert platform.get_terminal() == "windows-terminal"


def test_terminal_term_program(monkeypatch):
    monkeypatch.setenv("TERM_PROGRAM", "WezTerm")
    assert platform.get_terminal() == "WezTerm"


def test_terminal_fallback(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-256color")
    assert platform.get_terminal() == "xterm-256color"


def test_detect_shape():
    info = platform.detect()
    assert info.os in {"termux", "windows", "macos", "linux"}
    assert info.width > 0
    assert isinstance(info.unicode_ok, bool)
    assert isinstance(info.color_ok, bool)


def test_shell_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("ComSpec", r"C:\Windows\system32\cmd.exe")
    assert platform.get_shell().endswith("cmd.exe")
