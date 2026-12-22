import os
import zipfile

import pytest

from utils.exporter import export_zip


def test_zip_contents(tmp_path):
    src = tmp_path / "proj"
    (src / "sub").mkdir(parents=True)
    (src / "a.txt").write_text("A")
    (src / "sub" / "b.txt").write_text("B")
    (src / ".git").mkdir()
    (src / ".git" / "config").write_text("token-url")
    dest = tmp_path / "out.zip"
    export_zip(src, dest)
    with zipfile.ZipFile(dest) as archive:
        assert set(archive.namelist()) == {"proj/a.txt", "proj/sub/b.txt"}
        assert archive.read("proj/a.txt") == b"A"


def test_missing_src(tmp_path):
    with pytest.raises(ValueError):
        export_zip(tmp_path / "nope", tmp_path / "out.zip")


def test_dest_inside_src(tmp_path):
    src = tmp_path / "proj"
    src.mkdir()
    with pytest.raises(ValueError):
        export_zip(src, src / "out.zip")


def test_dest_parent_created(tmp_path):
    src = tmp_path / "proj"
    src.mkdir()
    (src / "f.txt").write_text("x")
    dest = tmp_path / "deep" / "nested" / "out.zip"
    export_zip(src, dest)
    assert dest.is_file()


@pytest.mark.skipif(os.name != "posix", reason="symlinks")
def test_symlink_skipped(tmp_path):
    src = tmp_path / "proj"
    src.mkdir()
    (src / "real.txt").write_text("x")
    outside = tmp_path / "outside.txt"
    outside.write_text("secret")
    (src / "link").symlink_to(outside)
    export_zip(src, tmp_path / "out.zip")
    with zipfile.ZipFile(tmp_path / "out.zip") as archive:
        assert archive.namelist() == ["proj/real.txt"]
