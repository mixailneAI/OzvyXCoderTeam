import pytest
import requests

from core.github.client import GitHubError
from tools import github_tools, web

DDG_HTML = '''
<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fdoc">
Example <b>Doc</b></a>
<a class="result__a" href="https://other.example/page">Other</a>
'''


class FakeResponse:
    def __init__(self, status=200, text=""):
        self.status_code = status
        self.text = text


def test_strip_html():
    html = "<style>x{}</style><p>Hello <b>world</b></p><script>bad()</script>"
    assert web.strip_html(html) == "Hello world"


def test_fetch_url_ok(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(text="body"))
    assert web.fetch_url("https://x") == "body"


def test_fetch_url_error_status(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(status=404))
    assert web.fetch_url("https://x") == ""


def test_fetch_url_network_failure(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(requests, "get", boom)
    assert web.fetch_url("https://x") == ""


def test_read_docs_strips(monkeypatch):
    monkeypatch.setattr(requests, "get",
                        lambda *a, **k: FakeResponse(text="<p>Docs <i>here</i></p>"))
    assert web.read_docs("https://x") == "Docs here"


def test_web_search_decodes_redirect(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(text=DDG_HTML))
    hits = web.web_search("python")
    assert hits[0]["url"] == "https://example.com/doc"
    assert hits[0]["title"] == "Example Doc"
    assert hits[1]["url"] == "https://other.example/page"


def test_web_search_limit(monkeypatch):
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResponse(text=DDG_HTML))
    assert len(web.web_search("python", limit=1)) == 1


def test_web_search_empty_query():
    assert web.web_search("   ") == []


def test_web_search_failure(monkeypatch):
    def boom(*a, **k):
        raise requests.Timeout("slow")

    monkeypatch.setattr(requests, "get", boom)
    assert web.web_search("python") == []


@pytest.mark.parametrize(("text", "expected"), [
    ("owner/name", ("owner", "name")),
    ("https://github.com/owner/name", ("owner", "name")),
    ("https://github.com/owner/name.git", ("owner", "name")),
    ("git@github.com:owner/name.git", ("owner", "name")),
    ("nonsense", None),
])
def test_parse_repo(text, expected):
    assert github_tools.parse_repo(text) == expected


def test_read_file_bad_repo():
    with pytest.raises(GitHubError):
        github_tools.read_file("nonsense", "a.py")


def test_no_token_raises(home):
    from core.github import credentials

    credentials.discover()
    with pytest.raises(GitHubError):
        github_tools.list_repo("owner/name")
