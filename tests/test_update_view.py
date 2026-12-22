import pytest

from core import updater
from core.config import Config
from executors.runners import RunResult
from ui import update_view


@pytest.fixture(autouse=True)
def _no_token(monkeypatch):
    monkeypatch.setattr(update_view, "get_token", lambda **kwargs: None)


def fake_check(available, commits=0, detail="ok"):
    return lambda repo, force=False: updater.UpdateInfo(available, commits, detail)


def test_no_update_is_silent(monkeypatch):
    monkeypatch.setattr(updater, "check", fake_check(False, detail="no git remote"))
    out = []
    assert update_view.offer(Config(), out.append) is False
    assert out == []


def test_force_reports_reason(monkeypatch):
    monkeypatch.setattr(updater, "check", fake_check(False, detail="no git remote"))
    out = []
    update_view.offer(Config(), out.append, force=True)
    assert "no git remote" in "\n".join(out)


def test_declined_does_not_apply(monkeypatch):
    monkeypatch.setattr(updater, "check", fake_check(True, 3))
    monkeypatch.setattr(updater, "changelog", lambda repo, limit=30: "CHANGELOG BODY")
    applied = []
    monkeypatch.setattr(updater, "apply",
                        lambda repo, token=None: applied.append(1) or RunResult([], 0, "", ""))
    out = []
    assert update_view.offer(Config(), out.append, confirm=lambda message: False) is False
    assert applied == []
    assert "CHANGELOG BODY" in "\n".join(out)


def test_apply_then_restart(monkeypatch):
    monkeypatch.setattr(updater, "check", fake_check(True, 2))
    monkeypatch.setattr(updater, "changelog", lambda repo, limit=30: "")
    applied, restarted = [], []
    monkeypatch.setattr(updater, "apply",
                        lambda repo, token=None: applied.append(1) or RunResult([], 0, "", ""))
    monkeypatch.setattr(updater, "restart", lambda repo: restarted.append(1))
    assert update_view.offer(Config(), [].append, confirm=lambda message: True) is True
    assert applied == [1]
    assert restarted == [1]


def test_apply_failure_no_restart(monkeypatch):
    monkeypatch.setattr(updater, "check", fake_check(True, 1))
    monkeypatch.setattr(updater, "changelog", lambda repo, limit=30: "")
    restarted = []
    monkeypatch.setattr(updater, "apply", lambda repo, token=None: RunResult([], 1, "", "boom"))
    monkeypatch.setattr(updater, "restart", lambda repo: restarted.append(1))
    out = []
    assert update_view.offer(Config(), out.append, confirm=lambda message: True) is False
    assert restarted == []
    assert "boom" in "\n".join(out)


def test_handle_usage():
    out = []
    update_view.handle("frobnicate", Config(), out.append)
    assert "usage" in out[0]
