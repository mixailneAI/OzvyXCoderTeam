import shutil
from pathlib import Path

import pytest

from core.github import repo_ops

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


def make_repo(tmp_path: Path) -> Path:
    work = tmp_path / "work"
    assert repo_ops.init(work).ok
    repo_ops.ensure_identity(work, "Tester", "tester@example.com")
    return work


def commit_file(work: Path, name: str, text: str, message: str) -> None:
    (work / name).write_text(text, encoding="utf-8")
    assert repo_ops.add(work).ok
    assert repo_ops.commit(work, message).ok


def test_init_commit_branch(tmp_path):
    work = make_repo(tmp_path)
    assert repo_ops.is_repo(work)
    commit_file(work, "a.txt", "a", "first")
    assert repo_ops.current_branch(work) == "main"
    assert repo_ops.status(work).strip() == ""


def test_is_repo_false(tmp_path):
    assert not repo_ops.is_repo(tmp_path)


def test_ensure_identity_keeps_existing(tmp_path):
    work = make_repo(tmp_path)
    assert repo_ops.ensure_identity(work, "Other", "other@example.com") is False


def test_remote_set_and_update(tmp_path):
    work = make_repo(tmp_path)
    assert repo_ops.set_remote(work, "https://example.com/a.git").ok
    assert repo_ops.remote_url(work) == "https://example.com/a.git"
    assert repo_ops.set_remote(work, "https://example.com/b.git").ok
    assert repo_ops.remote_url(work) == "https://example.com/b.git"


def test_push_to_local_bare(tmp_path):
    bare = tmp_path / "remote.git"
    assert repo_ops.git(["init", "--bare", "-b", "main", str(bare)], tmp_path).ok
    work = make_repo(tmp_path)
    commit_file(work, "a.txt", "a", "first")
    repo_ops.set_remote(work, str(bare))
    result = repo_ops.push(work)
    assert result.ok, result.output


def test_push_rebases_when_behind(tmp_path):
    bare = tmp_path / "remote.git"
    repo_ops.git(["init", "--bare", "-b", "main", str(bare)], tmp_path)
    first = make_repo(tmp_path)
    commit_file(first, "a.txt", "a", "first")
    repo_ops.set_remote(first, str(bare))
    assert repo_ops.push(first).ok

    second = tmp_path / "second"
    assert repo_ops.clone(str(bare), second).ok
    repo_ops.ensure_identity(second, "Tester", "tester@example.com")

    commit_file(first, "b.txt", "b", "second")
    assert repo_ops.push(first).ok

    commit_file(second, "c.txt", "c", "third")
    result = repo_ops.push(second)
    assert result.ok, result.output
    assert repo_ops.conflicted_files(second) == []
