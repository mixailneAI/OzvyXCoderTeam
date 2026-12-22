import shutil

import pytest

from core.config import Config
from core.github import repo_ops
from core.github.publish import publish
from core.project.project import Project
from core.workspace import workspace

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


@pytest.fixture(autouse=True)
def _no_token(monkeypatch):
    import core.github.publish as module
    monkeypatch.setattr(module, "get_token", lambda **kwargs: None)


def make_project():
    workspace.create("demo")
    return Project.open("demo")


def make_cfg(**kwargs):
    base = {"mode": "auto", "git_name": "T", "git_email": "t@e"}
    base.update(kwargs)
    return Config(**base)


def test_nothing_to_commit(home):
    project = make_project()
    result = publish(project, make_cfg(), echo=[].append)
    assert not result.committed
    assert result.detail == "nothing to commit"


def test_commit_success(home):
    project = make_project()
    (project.path / "a.txt").write_text("a", encoding="utf-8")
    result = publish(project, make_cfg(), echo=[].append, message="add a")
    assert result.committed
    assert not result.pushed
    assert repo_ops.status(project.path).strip() == ""


def test_commit_declined(home):
    project = make_project()
    (project.path / "a.txt").write_text("a", encoding="utf-8")
    result = publish(project, make_cfg(mode="confirm"), echo=[].append,
                     confirm=lambda message: False)
    assert not result.committed
    assert result.detail == "commit cancelled"


def test_push_without_remote(home):
    project = make_project()
    (project.path / "a.txt").write_text("a", encoding="utf-8")
    result = publish(project, make_cfg(auto_push=True), echo=[].append)
    assert result.committed
    assert not result.pushed
    assert "no remote" in result.detail


def test_push_to_local_bare(home, tmp_path):
    bare = tmp_path / "remote.git"
    assert repo_ops.git(["init", "--bare", "-b", "main", str(bare)], tmp_path).ok
    project = make_project()
    (project.path / "a.txt").write_text("a", encoding="utf-8")
    repo_ops.init(project.path)
    repo_ops.set_remote(project.path, str(bare))
    result = publish(project, make_cfg(auto_push=True), echo=[].append)
    assert result.committed
    assert result.pushed, result.detail


def test_push_disabled_by_default(home, tmp_path):
    bare = tmp_path / "remote.git"
    repo_ops.git(["init", "--bare", "-b", "main", str(bare)], tmp_path)
    project = make_project()
    (project.path / "a.txt").write_text("a", encoding="utf-8")
    repo_ops.init(project.path)
    repo_ops.set_remote(project.path, str(bare))
    result = publish(project, make_cfg(), echo=[].append)
    assert result.committed
    assert not result.pushed
