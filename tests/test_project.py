import os

import pytest

from core.project.project import Project


def test_create_open(home):
    created = Project.create("calc")
    opened = Project.open("calc")
    assert opened.path == created.path


def test_open_missing(home):
    with pytest.raises(FileNotFoundError):
        Project.open("nope")


def test_write_read_roundtrip(home):
    project = Project.create("calc")
    project.write_file("src/main.py", "print(1)\n")
    assert project.read_file("src/main.py") == "print(1)\n"
    assert project.list_files() == ["src/main.py"]


@pytest.mark.parametrize("rel", ["../evil.txt", "../../etc/passwd", "/tmp/evil.txt"])
def test_safe_path_blocks_escape(home, rel):
    project = Project.create("calc")
    with pytest.raises(ValueError):
        project.write_file(rel, "x")


def test_safe_path_absolute_inside_ok(home):
    project = Project.create("calc")
    inside = str(project.path / "ok.txt")
    project.write_file(inside, "yes")
    assert project.read_file("ok.txt") == "yes"


def test_write_empty_rel(home):
    project = Project.create("calc")
    with pytest.raises(ValueError):
        project.write_file("", "x")


@pytest.mark.skipif(os.name != "posix", reason="symlinks")
def test_symlink_escape_blocked(home, tmp_path):
    project = Project.create("calc")
    outside = tmp_path / "secret.txt"
    outside.write_text("secret")
    (project.path / "link").symlink_to(outside)
    with pytest.raises(ValueError):
        project.read_file("link")
    assert "link" not in project.list_files()


def test_list_skips_git(home):
    project = Project.create("calc")
    project.write_file("a.py", "x")
    project.write_file(".git/config", "token")
    assert project.list_files() == ["a.py"]


def test_safe_path_public(home):
    project = Project.create("calc")
    assert project.safe_path("a.py") == (project.path / "a.py").resolve()
    with pytest.raises(ValueError):
        project.safe_path("../evil")
