import base64
import json

import pytest
import requests

from core.github.client import GitHubClient, GitHubError


class FakeResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code = status
        self._payload = payload
        self.text = text or (json.dumps(payload) if payload is not None else "")
        self.content = b"x" if self.text else b""

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


@pytest.fixture
def calls(monkeypatch):
    recorded = []

    def fake_request(method, url, **kwargs):
        recorded.append((method, url, kwargs))
        return FakeResponse(payload={"login": "mixailneAI"})

    monkeypatch.setattr(requests, "request", fake_request)
    return recorded


def make_client():
    return GitHubClient("ghp_" + "s" * 36)


def test_whoami(calls):
    assert make_client().whoami() == "mixailneAI"
    method, url, kwargs = calls[0]
    assert method == "GET"
    assert url == "https://api.github.com/user"
    assert kwargs["headers"]["Authorization"].startswith("Bearer ")
    assert kwargs["timeout"] == 30.0


def test_empty_token_rejected():
    with pytest.raises(ValueError):
        GitHubClient("")


@pytest.mark.parametrize(("status", "kind"), [
    (401, "permanent"), (404, "permanent"), (429, "temporary"), (500, "temporary"),
])
def test_error_classification(monkeypatch, status, kind):
    monkeypatch.setattr(requests, "request",
                        lambda *a, **k: FakeResponse(status=status, text="denied"))
    with pytest.raises(GitHubError) as excinfo:
        make_client().whoami()
    assert excinfo.value.kind == kind
    assert excinfo.value.status == status


def test_error_redacts_token(monkeypatch):
    token = "ghp_supersecrettoken"
    monkeypatch.setattr(requests, "request",
                        lambda *a, **k: FakeResponse(status=401, text=f"bad {token}"))
    with pytest.raises(GitHubError) as excinfo:
        GitHubClient(token).whoami()
    assert token not in str(excinfo.value)


def test_network_error(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(requests, "request", boom)
    with pytest.raises(GitHubError) as excinfo:
        make_client().whoami()
    assert excinfo.value.kind == "temporary"


def test_create_repo_payload(calls):
    make_client().create_repo("demo", private=True, description="d")
    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url.endswith("/user/repos")
    assert kwargs["json"] == {"name": "demo", "private": True,
                              "description": "d", "auto_init": False}


def test_read_file_decodes_base64(monkeypatch):
    content = base64.b64encode("print(1)\n".encode("utf-8")).decode("ascii")
    monkeypatch.setattr(requests, "request",
                        lambda *a, **k: FakeResponse(
                            payload={"encoding": "base64", "content": content}))
    assert make_client().read_file("o", "n", "main.py") == "print(1)\n"


def test_read_file_rejects_non_file(monkeypatch):
    monkeypatch.setattr(requests, "request",
                        lambda *a, **k: FakeResponse(payload=[{"path": "a"}]))
    with pytest.raises(GitHubError):
        make_client().read_file("o", "n", "dir")


def test_get_tree_filters_blobs(monkeypatch):
    payload = {"tree": [{"path": "a.py", "type": "blob"}, {"path": "sub", "type": "tree"}]}
    monkeypatch.setattr(requests, "request", lambda *a, **k: FakeResponse(payload=payload))
    assert make_client().get_tree("o", "n") == ["a.py"]


def test_list_files_wraps_single(monkeypatch):
    monkeypatch.setattr(requests, "request", lambda *a, **k: FakeResponse(
        payload={"path": "a.py", "type": "file"}))
    items = make_client().list_files("o", "n", "a.py")
    assert len(items) == 1
    assert items[0]["path"] == "a.py"


def test_create_pr_payload(calls):
    make_client().create_pr("o", "n", title="T", body="", head="feat", base="main")
    method, url, kwargs = calls[0]
    assert method == "POST"
    assert url.endswith("/repos/o/n/pulls")
    assert kwargs["json"]["head"] == "feat"
