from core import secrets as guard


def test_is_secret_file():
    for name in ("key.txt", ".env", ".env.local", "server.pem", "id_rsa", ".netrc"):
        assert guard.is_secret_file(name), name
    for name in ("main.py", "README.md", ".gitignore", "secrets_view.py"):
        assert not guard.is_secret_file(name), name


def test_find_github_token():
    token = "ghp_" + "a" * 36
    assert "github-token" in guard.find_secrets(f'TOKEN = "{token}"')


def test_find_stored_key(monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: ["abcdefgh12345678"])
    assert "stored-key" in guard.find_secrets("key=abcdefgh12345678")


def test_redact_replaces_value(monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: ["abcdefgh12345678"])
    clean = guard.redact_text("key=abcdefgh12345678 end")
    assert "abcdefgh12345678" not in clean
    assert guard.REDACTED in clean


def test_redact_pattern_without_store(monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    token = "ghp_" + "b" * 36
    assert token not in guard.redact_text(token)


def test_clean_text_untouched(monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    assert guard.redact_text("print('hello')") == "print('hello')"


def test_private_key_header_detected():
    header = "-----BEGIN " + "RSA PRIVATE KEY-----"
    assert "private-key" in guard.find_secrets(header)


def test_scan_flags_secret_file(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    (tmp_path / "key.txt").write_text("x", encoding="utf-8")
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    assert guard.scan_tree(tmp_path) == ["key.txt"]


def test_scan_flags_content(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    (tmp_path / "cfg.py").write_text('T = "' + "ghp_" + "c" * 36 + '"\n', encoding="utf-8")
    assert guard.scan_tree(tmp_path) == ["cfg.py"]


def test_scrub_rewrites_and_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    target = tmp_path / "cfg.py"
    target.write_text('T = "' + "ghp_" + "d" * 36 + '"\n', encoding="utf-8")
    changed = guard.scrub_tree(tmp_path)
    assert changed == ["cfg.py"]
    assert guard.REDACTED in target.read_text(encoding="utf-8")
    assert guard.scan_tree(tmp_path) == []


def test_scrub_skips_git_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "known_secrets", lambda: [])
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text("ghp_" + "e" * 36, encoding="utf-8")
    assert guard.scrub_tree(tmp_path) == []
