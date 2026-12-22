import shutil
import time

import pytest

from core import updater
from core.github import repo_ops

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def test_should_check_without_stamp(home):
    assert updater.should_check() is True


def test_throttle_after_mark(home):
    updater.mark_checked()
    assert updater.should_check() is False


def test_throttle_expires(home):
    updater.mark_checked()
    path = updater.stamp_path()
    old = time.time() - updater.CHECK_INTERVAL - 10
    import os
    os.utime(path, (old, old))
    assert updater.should_check() is True


def test_not_a_checkout(home, tmp_path):
    info = updater.check(tmp_path / "nope", force=True)
    assert not info.available
    assert "not a git checkout" in info.detail


@needs_git
def test_no_remote(home, tmp_path):
    repo = tmp_path / "repo"
    repo_ops.init(repo)
    info = updater.check(repo, force=True)
    assert not info.available
    assert "no git remote" in info.detail


@needs_git
def test_recent_check_skips(home, tmp_path):
    repo = tmp_path / "repo"
    repo_ops.init(repo)
    repo_ops.set_remote(repo, str(tmp_path / "missing.git"))
    updater.mark_checked()
    info = updater.check(repo)
    assert "checked recently" in info.detail


@needs_git
def test_detects_and_applies_update(home, tmp_path):
    bare = tmp_path / "remote.git"
    assert repo_ops.git(["init", "--bare", "-b", "main", str(bare)], tmp_path).ok
    work = tmp_path / "work"
    repo_ops.init(work)
    repo_ops.ensure_identity(work, "T", "t@e")
    (work / "a.txt").write_text("a", encoding="utf-8")
    repo_ops.add(work)
    repo_ops.commit(work, "first")
    repo_ops.set_remote(work, str(bare))
    assert repo_ops.push(work).ok

    clone = tmp_path / "clone"
    assert repo_ops.clone(str(bare), clone).ok

    (work / "b.txt").write_text("b", encoding="utf-8")
    repo_ops.add(work)
    repo_ops.commit(work, "second")
    assert repo_ops.push(work).ok

    info = updater.check(clone, force=True)
    assert info.available
    assert info.commits == 1

    assert updater.apply(clone).ok
    after = updater.check(clone, force=True)
    assert not after.available
    assert after.commits == 0


@needs_git
def test_changelog_missing(home, tmp_path):
    assert updater.changelog(tmp_path) == ""


@needs_git
def test_changelog_read(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text("# Changelog\nline\n", encoding="utf-8")
    assert "Changelog" in updater.changelog(tmp_path)
