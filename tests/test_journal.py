import journal
import pytest


@pytest.fixture
def jroot(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "ROOT", tmp_path)
    (tmp_path / "sub").mkdir()
    return tmp_path


def text(jroot):
    return (jroot / "allcode.md").read_text(encoding="utf-8")


def test_init_idempotent(jroot):
    journal.init()
    journal.init()
    assert text(jroot).count("# OzvyXCoderTeam") == 1


def test_add_full_content(jroot):
    (jroot / "sub" / "a.py").write_text("VALUE = 42\n", encoding="utf-8")
    journal.add("sub/a.py", "test module", deps="core", exports="VALUE")
    body = text(jroot)
    assert "## sub/a.py" in body
    assert "VALUE = 42" in body
    assert "**Создан:**" in body
    assert "**Зависит от:** core" in body


def test_update_keeps_old_version(jroot):
    target = jroot / "sub" / "a.py"
    target.write_text("V1 = 1\n", encoding="utf-8")
    journal.add("sub/a.py", "m")
    target.write_text("V2 = 2\n", encoding="utf-8")
    journal.add("sub/a.py", "m", reason="refactor")
    body = text(jroot)
    assert "## sub/a.py (v2)" in body
    assert "**Обновлён:**" in body
    assert "**Причина:** refactor" in body
    assert "V1 = 1" in body and "V2 = 2" in body


def test_fence_escalation(jroot):
    bt = "`" * 3
    (jroot / "doc.md").write_text(f"# Doc\n\n{bt}bash\necho hi\n{bt}\n", encoding="utf-8")
    journal.add("doc.md", "docs")
    assert "`" * 4 + "markdown" in text(jroot)


def test_binary_metadata_only(jroot):
    (jroot / "img.png").write_bytes(b"\x89PNG\x00\xff")
    journal.add("img.png", "asset")
    body = text(jroot)
    assert "**Бинарный:**" in body
    assert "sha256=" in body


def test_check_finds_missing(jroot):
    (jroot / "a.py").write_text("X = 1\n", encoding="utf-8")
    assert journal.check() == ["a.py"]
    journal.add("a.py", "m")
    assert journal.check() == []


def test_refuses_journal_itself(jroot):
    with pytest.raises(ValueError):
        journal.add("allcode.md", "m")


def test_refuses_secret_file(jroot):
    (jroot / "key.txt").write_text("mistral=value\n", encoding="utf-8")
    with pytest.raises(ValueError):
        journal.add("key.txt", "secrets")


def test_redacts_known_secret(jroot, monkeypatch):
    from core import secrets as guard

    monkeypatch.setattr(guard, "known_secrets", lambda: ["abcdefgh12345678"])
    (jroot / "a.py").write_text('KEY = "abcdefgh12345678"\n', encoding="utf-8")
    journal.add("a.py", "m")
    body = text(jroot)
    assert "abcdefgh12345678" not in body
    assert "***" in body


def test_check_ignores_secret_files(jroot):
    (jroot / "key.txt").write_text("x", encoding="utf-8")
    assert journal.check() == []
