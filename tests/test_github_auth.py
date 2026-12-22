import pytest

from core import config as cfgmod
from core.github import auth


def test_headers_shape():
    heads = auth.headers("ghp_secret")
    assert heads["Authorization"] == "Bearer ghp_secret"
    assert heads["Accept"] == "application/vnd.github+json"
    assert "User-Agent" in heads


def test_redact_plain_and_basic():
    token = "ghp_supersecret"
    basic = auth.basic_auth(token)
    text = f"url https://x:{token}@github.com and header {basic}"
    clean = auth.redact(text, token)
    assert token not in clean
    assert basic not in clean
    assert clean.count("***") == 2


def test_redact_without_token():
    assert auth.redact("plain", None) == "plain"


@pytest.fixture(autouse=True)
def _no_device_creds(monkeypatch):
    from core.github import credentials

    monkeypatch.setattr(credentials, 'discover', lambda: None)


def test_has_token(home):
    assert auth.has_token() is False
    cfgmod.set_key("github", "ghp_" + "x" * 36)
    assert auth.has_token() is True


def test_get_token_non_interactive(home):
    assert auth.get_token(interactive=False) is None


def test_has_token_from_device(home, monkeypatch):
    from core.github import credentials

    monkeypatch.setattr(credentials, "discover",
                        lambda: credentials.Discovery("ghp_env", "env GITHUB_TOKEN"))
    assert auth.has_token() is True
    assert auth.token_status() == "env GITHUB_TOKEN"
