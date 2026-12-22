from core.sandbox import isolation


def test_clean_env_drops_secrets(monkeypatch, tmp_path):
    monkeypatch.setenv("GITHUB_TOKEN", "x" * 20)
    monkeypatch.setenv("MISTRAL_API_KEY", "y" * 20)
    monkeypatch.setenv("MY_SECRET", "z" * 20)
    monkeypatch.setenv("KEEP_ME", "ok")
    env = isolation.clean_env(tmp_path)
    assert "GITHUB_TOKEN" not in env
    assert "MISTRAL_API_KEY" not in env
    assert "MY_SECRET" not in env
    assert env["KEEP_ME"] == "ok"


def test_clean_env_redirects_home(tmp_path):
    env = isolation.clean_env(tmp_path)
    assert env["HOME"] == str(tmp_path)
    assert env["XDG_CONFIG_HOME"].startswith(str(tmp_path))
    assert env["GIT_CONFIG_NOSYSTEM"] == "1"
    assert env["GIT_TERMINAL_PROMPT"] == "0"


def test_scratch_home_created(home):
    project = home / "ozvyx-workspace" / "calc"
    project.mkdir(parents=True)
    scratch = isolation.scratch_home(project)
    assert scratch.is_dir()
    assert (scratch / "tmp").is_dir()
    assert scratch != home


def test_restricted_keeps_command(home):
    project = home / "ozvyx-workspace" / "calc"
    project.mkdir(parents=True)
    command, env, info = isolation.prepare(["python3", "a.py"], project)
    assert command == ["python3", "a.py"]
    assert info.mode == "restricted"
    assert env["HOME"] != str(home)


def test_bwrap_unavailable_on_termux(monkeypatch):
    isolation.reset_cache()
    monkeypatch.setattr(isolation, "os_kind", lambda: "termux")
    assert isolation.bwrap_available() is False
    isolation.reset_cache()


def test_bwrap_falls_back_when_missing(home, monkeypatch):
    project = home / "ozvyx-workspace" / "calc"
    project.mkdir(parents=True)
    monkeypatch.setattr(isolation, "bwrap_available", lambda: False)
    command, _, info = isolation.prepare(["python3", "a.py"], project, "bwrap")
    assert command == ["python3", "a.py"]
    assert info.mode == "restricted"


def test_bwrap_wraps_when_available(home, monkeypatch):
    project = home / "ozvyx-workspace" / "calc"
    project.mkdir(parents=True)
    monkeypatch.setattr(isolation, "bwrap_available", lambda: True)
    command, _, info = isolation.prepare(["python3", "a.py"], project, "bwrap")
    assert command[0] == "bwrap"
    assert info.mode == "bwrap"
    assert command[-2:] == ["python3", "a.py"]


def test_describe_mentions_limit():
    body = "\n".join(isolation.describe("restricted"))
    assert "restricted" in body
    assert "NOT blocked" in body


def test_clean_env_preserves_rustup_home(tmp_path, monkeypatch):
    original_home = tmp_path / "original-home"
    rustup_home = original_home / ".rustup"
    rustup_home.mkdir(parents=True)

    monkeypatch.setattr(isolation.Path, "home", lambda: original_home)
    monkeypatch.delenv("RUSTUP_HOME", raising=False)

    env = isolation.clean_env(tmp_path / "sandbox-home")

    assert env["HOME"] == str(tmp_path / "sandbox-home")
    assert env["RUSTUP_HOME"] == str(rustup_home)


def test_clean_env_preserves_explicit_rustup_home(tmp_path, monkeypatch):
    rustup_home = tmp_path / "custom-rustup"
    monkeypatch.setenv("RUSTUP_HOME", str(rustup_home))

    env = isolation.clean_env(tmp_path / "sandbox-home")

    assert env["HOME"] == str(tmp_path / "sandbox-home")
    assert env["RUSTUP_HOME"] == str(rustup_home)
