import os
import stat

from utils import helpers


def test_version_matches_pyproject():
    import tomllib
    data = tomllib.loads((helpers.repo_root() / "pyproject.toml").read_text(encoding="utf-8"))
    assert helpers.get_version() == data["project"]["version"]


def test_atomic_write_creates_parents(tmp_path):
    target = tmp_path / "a" / "b" / "file.txt"
    helpers.atomic_write_text(target, "hello\n")
    assert target.read_text(encoding="utf-8") == "hello\n"
    assert list(target.parent.glob("*.tmp")) == []


def test_atomic_write_overwrites(tmp_path):
    target = tmp_path / "f.txt"
    helpers.atomic_write_text(target, "one")
    helpers.atomic_write_text(target, "two")
    assert target.read_text(encoding="utf-8") == "two"


def test_atomic_write_mode(tmp_path):
    target = tmp_path / "secret.txt"
    helpers.atomic_write_text(target, "x", mode=0o600)
    if os.name == "posix":
        assert stat.S_IMODE(target.stat().st_mode) == 0o600
