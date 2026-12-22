import pytest

from core.config import Config
from core.github.client import GitHubError
from ui import github_view as view


class FakeClient:
    def __init__(self):
        self.created = []
        self.prs = []

    def whoami(self):
        return "mixailneAI"

    def create_repo(self, name, *, private=False, description=""):
        self.created.append((name, private))
        return {"full_name": f"mixailneAI/{name}",
                "html_url": f"https://github.com/mixailneAI/{name}"}

    def list_files(self, owner, name, path="", ref=None):
        return [{"type": "file", "path": "main.py"}]

    def read_file(self, owner, name, path, ref=None):
        return "print(1)\n"

    def create_pr(self, owner, name, *, title, body, head, base):
        self.prs.append((head, base, title))
        return {"html_url": "https://github.com/o/n/pull/1"}


@pytest.fixture(autouse=True)
def _no_device_creds(monkeypatch):
    from core.github import credentials

    monkeypatch.setattr(credentials, 'discover', lambda: None)


def test_status_without_token(home):
    out = []
    view.handle("", Config(), out.append)
    assert "token: absent" in out[0]


def test_no_token_blocks_commands(home):
    out = []
    view.handle("whoami", Config(), out.append)
    assert "No GitHub token" in out[0]


def test_whoami(home):
    out = []
    view.handle("whoami", Config(), out.append, client=FakeClient())
    assert "mixailneAI" in out[0]


def test_create_confirmed(home):
    client = FakeClient()
    out = []
    view.handle("create demo --private", Config(mode="confirm"), out.append,
                confirm=lambda message: True, client=client)
    assert client.created == [("demo", True)]
    assert "created:" in "\n".join(out)


def test_create_declined(home):
    client = FakeClient()
    out = []
    view.handle("create demo", Config(mode="confirm"), out.append,
                confirm=lambda message: False, client=client)
    assert client.created == []
    assert "cancelled" in out[0]


def test_create_auto_no_confirm(home):
    client = FakeClient()
    out = []
    view.handle("create demo", Config(mode="auto"), out.append, client=client)
    assert client.created == [("demo", False)]


def test_ls(home):
    out = []
    view.handle("ls o/n", Config(), out.append, client=FakeClient())
    assert "main.py" in "\n".join(out)


def test_read(home):
    out = []
    view.handle("read o/n main.py", Config(), out.append, client=FakeClient())
    assert "print(1)" in out[0]


def test_bad_repo(home):
    out = []
    view.handle("ls justname", Config(), out.append, client=FakeClient())
    assert "owner/name" in out[0]


def test_pr_auto(home):
    client = FakeClient()
    out = []
    view.handle("pr o/n feat main Add feature", Config(mode="auto"), out.append, client=client)
    assert client.prs == [("feat", "main", "Add feature")]


def test_error_reported(home):
    class Boom(FakeClient):
        def whoami(self):
            raise GitHubError("HTTP 401: bad", status=401, kind="permanent")

    out = []
    view.handle("whoami", Config(), out.append, client=Boom())
    assert "github:" in out[0]


def test_usage(home):
    out = []
    view.handle("frobnicate", Config(), out.append, client=FakeClient())
    assert "usage" in out[0]


def test_status_shows_source(home, monkeypatch):
    from core.github import credentials

    monkeypatch.setattr(credentials, "discover",
                        lambda: credentials.Discovery("ghp_env", "env GITHUB_TOKEN"))
    out = []
    view.handle("", Config(), out.append)
    assert "env GITHUB_TOKEN" in out[0]


def test_login_imports_device_token(home, monkeypatch):
    from core import config as cfgmod
    from core.github import credentials

    token = "ghp_" + "y" * 36
    monkeypatch.setattr(credentials, "discover",
                        lambda: credentials.Discovery(token, "env GITHUB_TOKEN"))
    out = []
    view.handle("login", Config(mode="auto"), out.append)
    assert cfgmod.get_key("github") == token
    assert "imported" in "\n".join(out)


def test_login_declined(home, monkeypatch):
    from core import config as cfgmod
    from core.github import credentials

    monkeypatch.setattr(credentials, "discover",
                        lambda: credentials.Discovery("ghp_z" * 8, "gh CLI"))
    out = []
    view.handle("login", Config(mode="confirm"), out.append, confirm=lambda message: False)
    assert cfgmod.get_key("github") is None
    assert "skipped" in "\n".join(out)
