import json

import pytest
import requests

from core.llm_providers import LLMError, MistralProvider, OpenAICompatibleProvider

OK_PAYLOAD = {"choices": [{"message": {"content": "hi"}}]}


class FakeResponse:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code = status
        self._payload = payload
        self.text = text or (json.dumps(payload) if payload is not None else "")

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


@pytest.fixture
def calls(monkeypatch):
    recorded = []

    def fake_post(url, **kwargs):
        recorded.append((url, kwargs))
        return FakeResponse(payload=OK_PAYLOAD)

    monkeypatch.setattr(requests, "post", fake_post)
    return recorded


def test_success_request_shape(calls):
    provider = MistralProvider("k" * 32)
    assert provider.chat([{"role": "user", "content": "hello"}], temperature=0.2) == "hi"
    url, kwargs = calls[0]
    assert url == "https://api.mistral.ai/v1/chat/completions"
    assert kwargs["headers"]["Authorization"] == "Bearer " + "k" * 32
    assert kwargs["json"]["model"] == "codestral-latest"
    assert kwargs["json"]["messages"] == [{"role": "user", "content": "hello"}]
    assert kwargs["json"]["temperature"] == 0.2
    assert kwargs["timeout"] == 60.0


@pytest.mark.parametrize(("status", "kind"), [
    (401, "permanent"), (403, "permanent"), (404, "permanent"),
    (429, "temporary"), (500, "temporary"),
])
def test_http_error_classification(monkeypatch, status, kind):
    monkeypatch.setattr(requests, "post",
                        lambda url, **kw: FakeResponse(status=status, text="denied"))
    with pytest.raises(LLMError) as excinfo:
        MistralProvider("k" * 32).chat([])
    assert excinfo.value.kind == kind
    assert excinfo.value.status == status


def test_error_redacts_key(monkeypatch):
    key = "supersecretkey123456"
    monkeypatch.setattr(requests, "post",
                        lambda url, **kw: FakeResponse(status=401, text=f"bad key {key}"))
    with pytest.raises(LLMError) as excinfo:
        MistralProvider(key).chat([])
    assert key not in str(excinfo.value)
    assert "***" in str(excinfo.value)


def test_network_error_temporary(monkeypatch):
    def boom(url, **kw):
        raise requests.Timeout("slow")

    monkeypatch.setattr(requests, "post", boom)
    with pytest.raises(LLMError) as excinfo:
        MistralProvider("k" * 32).chat([])
    assert excinfo.value.kind == "temporary"


def test_malformed_response_temporary(monkeypatch):
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(payload=None))
    with pytest.raises(LLMError) as excinfo:
        MistralProvider("k" * 32).chat([])
    assert excinfo.value.kind == "temporary"


def test_non_text_content_temporary(monkeypatch):
    payload = {"choices": [{"message": {"content": 123}}]}
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(payload=payload))
    with pytest.raises(LLMError):
        MistralProvider("k" * 32).chat([])


def test_for_catalog_driver(calls):
    provider = OpenAICompatibleProvider.for_catalog(
        "groq", "Groq", "https://api.groq.com/openai/v1/", "k" * 32, "llama-3.3-70b")
    assert provider.id == "groq"
    assert provider.chat([]) == "hi"
    url, kwargs = calls[0]
    assert url == "https://api.groq.com/openai/v1/chat/completions"
    assert kwargs["json"]["model"] == "llama-3.3-70b"
