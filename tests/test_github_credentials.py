import sys

import pytest

from core import config as cfgmod
from core.github import credentials as creds


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)


def test_from_env(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_env")
    found = creds.from_env()
    assert found.token == "ghp_env"
    assert found.source == "env GITHUB_TOKEN"


def test_from_env_blank(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "   ")
    assert creds.from_env() is None


def test_from_gh(monkeypatch):
    monkeypatch.setattr(creds, "_run", lambda cmd, stdin=None: "ghp_gh\n")
    found = creds.from_gh()
    assert found.token == "ghp_gh"
    assert found.source == "gh CLI"


def test_from_gh_absent(monkeypatch):
    monkeypatch.setattr(creds, "_run", lambda cmd, stdin=None: None)
    assert creds.from_gh() is None


def test_from_git_helper(monkeypatch):
    seen = {}

    def fake(cmd, stdin=None):
        seen["cmd"] = cmd
        seen["stdin"] = stdin
        return "protocol=https\nhost=github.com\nusername=x\npassword=ghp_helper\n"

    monkeypatch.setattr(creds, "_run", fake)
    found = creds.from_git_helper()
    assert found.token == "ghp_helper"
    assert seen["cmd"] == ["git", "credential", "fill"]
    assert "host=github.com" in seen["stdin"]


def test_from_git_helper_no_password(monkeypatch):
    monkeypatch.setattr(creds, "_run", lambda cmd, stdin=None: "protocol=https\n")
    assert creds.from_git_helper() is None


def test_credentials_file(home):
    (home / ".git-credentials").write_text("https://user:ghp_file@github.com\n", encoding="utf-8")
    found = creds.from_credentials_file()
    assert found.token == "ghp_file"
    assert found.source == "~/.git-credentials"


def test_credentials_file_other_host(home):
    (home / ".git-credentials").write_text("https://user:tok@gitlab.com\n", encoding="utf-8")
    assert creds.from_credentials_file() is None


def test_credentials_file_missing(home):
    assert creds.from_credentials_file() is None


@pytest.mark.parametrize(("url", "expected"), [
    ("https://u:t@github.com", "t"),
    ("https://github.com", ""),
    ("https://u:t@gitlab.com", ""),
    ("not-a-url", ""),
])
def test_token_from_url(url, expected):
    assert creds._token_from_url(url) == expected


def test_discover_order(monkeypatch):
    monkeypatch.setattr(creds, "from_env", lambda: creds.Discovery("a", "env"))
    monkeypatch.setattr(creds, "from_gh", lambda: creds.Discovery("b", "gh"))
    assert creds.discover().source == "env"


def test_resolve_prefers_store(home, monkeypatch):
    cfgmod.set_key("github", "ghp_" + "x" * 36)
    monkeypatch.setattr(creds, "from_env", lambda: creds.Discovery("other", "env"))
    assert creds.resolve_token(interactive=False).source.startswith("stored")


def test_resolve_uses_device(home, monkeypatch):
    monkeypatch.setattr(creds, "from_env",
                        lambda: creds.Discovery("ghp_env", "env GITHUB_TOKEN"))
    assert creds.resolve_token(interactive=False).token == "ghp_env"


def test_resolve_none(home, monkeypatch):
    for name in ("from_env", "from_gh", "from_git_helper", "from_credentials_file"):
        monkeypatch.setattr(creds, name, lambda: None)
    assert creds.resolve_token(interactive=False) is None


def test_run_real_success():
    assert creds._run([sys.executable, "-c", "print('ok')"]).strip() == "ok"


def test_run_timeout(monkeypatch):
    monkeypatch.setattr(creds, "TIMEOUT", 0.3)
    assert creds._run([sys.executable, "-c", "import time; time.sleep(10)"]) is None


def test_run_missing_binary():
    assert creds._run(["definitely-not-a-real-binary-xyz"]) is None
