import shutil

import pytest

from core import config as cfgmod
from core.config import Config
from core.workspace import workspace
from ui import git_view as view

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def make_cfg():
    workspace.create("calc")
    return Config(active_project="calc", mode="auto", git_name="T", git_email="t@e")


def test_no_active_project(home):
    out = []
    view.handle("status", Config(), out.append)
    assert "no active project" in out[0]


def test_status_not_repo(home):
    cfg = make_cfg()
    out = []
    view.handle("", cfg, out.append)
    assert "not a git repo" in "\n".join(out)


def test_init_commit_status(home):
    cfg = make_cfg()
    out = []
    view.handle("init", cfg, out.append)
    assert "initialized" in out[0]
    (workspace.project_dir("calc") / "a.txt").write_text("a", encoding="utf-8")
    view.handle("commit initial commit", cfg, out.append)
    assert "committed" in "\n".join(out)
    out.clear()
    view.handle("status", cfg, out.append)
    body = "\n".join(out)
    assert "branch: main" in body
    assert "changed: 0" in body


def test_push_without_remote(home):
    cfg = make_cfg()
    out = []
    view.handle("init", cfg, out.append)
    view.handle("push", cfg, out.append)
    assert "no remote" in "\n".join(out)


def test_identity_saved(home):
    cfg = Config()
    out = []
    view.handle("identity Alice alice@example.com", cfg, out.append)
    assert cfg.git_name == "Alice"
    assert cfgmod.load_config().git_email == "alice@example.com"


def test_commit_declined(home):
    cfg = make_cfg()
    cfg.mode = "confirm"
    out = []
    view.handle("init", cfg, out.append)
    view.handle("commit msg", cfg, out.append, confirm=lambda message: False)
    assert "cancelled" in "\n".join(out)


def test_force_push_asks_even_in_auto(home):
    cfg = make_cfg()
    asked = []
    out = []
    view.handle("init", cfg, out.append)
    view.handle("remote https://example.com/x.git", cfg, out.append)
    view.handle("push --force", cfg, out.append,
                confirm=lambda message: asked.append(message) or False)
    assert asked
    assert "cancelled" in "\n".join(out)


def test_usage(home):
    cfg = make_cfg()
    out = []
    view.handle("frobnicate", cfg, out.append)
    assert "usage" in out[0]


def test_add_stages(home):
    cfg = make_cfg()
    out = []
    view.handle("init", cfg, out.append)
    (workspace.project_dir("calc") / "a.txt").write_text("a", encoding="utf-8")
    view.handle("add", cfg, out.append)
    assert "staged" in "\n".join(out)


def test_commit_nothing(home):
    cfg = make_cfg()
    out = []
    view.handle("init", cfg, out.append)
    view.handle("commit empty", cfg, out.append)
    assert "nothing to commit" in "\n".join(out)
