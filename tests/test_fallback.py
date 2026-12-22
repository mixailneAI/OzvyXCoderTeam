import pytest

from core.llm_providers.base import LLMError, LLMProvider
from core.team.fallback import FallbackManager, build_order


@pytest.fixture(autouse=True)
def _no_retry_sleep(monkeypatch):
    """Retry backoff is logic, not wall-clock: never sleep in tests."""
    import core.team.fallback as module

    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)


class FakeProvider(LLMProvider):
    id = "fake"

    def __init__(self, result="ok", error=None):
        super().__init__("k" * 32)
        self.result = result
        self.error = error
        self.calls = 0

    def chat(self, messages, **options):
        self.calls += 1
        if self.error:
            raise self.error
        return self.result


def test_build_order_dedup():
    assert build_order("a", ["b", "a"], ["c", "b"]) == ["a", "b", "c"]
    assert build_order("", [], ["x"]) == ["x"]
    assert build_order("", [], []) == []


def test_success_returns_id_and_text():
    good = FakeProvider(result="hello")
    manager = FallbackManager(["a"], lambda pid: good)
    assert manager.call([{"role": "user", "content": "hi"}]) == ("a", "hello")


def test_permanent_switches_silently():
    bad = FakeProvider(error=LLMError("401", status=401, kind="permanent"))
    good = FakeProvider(result="ok")
    asked = []
    manager = FallbackManager(["a", "b"], {"a": bad, "b": good}.get,
                              ask=lambda msg: asked.append(msg) or True)
    assert manager.call([]) == ("b", "ok")
    assert asked == []


def test_temporary_asks_and_switches():
    bad = FakeProvider(error=LLMError("429", status=429, kind="temporary"))
    good = FakeProvider(result="ok")
    asked = []
    manager = FallbackManager(["a", "b"], {"a": bad, "b": good}.get,
                              ask=lambda msg: asked.append(msg) or True)
    assert manager.call([]) == ("b", "ok")
    assert len(asked) == 1


def test_temporary_declined_aborts():
    bad = FakeProvider(error=LLMError("429", status=429, kind="temporary"))
    manager = FallbackManager(["a", "b"], {"a": bad, "b": FakeProvider()}.get,
                              ask=lambda msg: False)
    with pytest.raises(LLMError, match="declined"):
        manager.call([])


def test_temporary_without_ask_continues():
    bad = FakeProvider(error=LLMError("500", status=500, kind="temporary"))
    good = FakeProvider(result="ok")
    manager = FallbackManager(["a", "b"], {"a": bad, "b": good}.get)
    assert manager.call([]) == ("b", "ok")


def test_failed_set_prevents_retry():
    bad = FakeProvider(error=LLMError("401", status=401, kind="permanent"))
    good = FakeProvider(result="ok")
    manager = FallbackManager(["a", "b"], {"a": bad, "b": good}.get)
    manager.call([])
    manager.call([])
    assert bad.calls == 1
    assert good.calls == 2


def test_factory_none_skipped():
    good = FakeProvider(result="ok")
    manager = FallbackManager(["missing", "b"], {"b": good}.get)
    assert manager.call([]) == ("b", "ok")


def test_all_fail_reports_every_error():
    a = FakeProvider(error=LLMError("401", status=401, kind="permanent"))
    b = FakeProvider(error=LLMError("500", status=500, kind="temporary"))
    manager = FallbackManager(["a", "b"], {"a": a, "b": b}.get)
    with pytest.raises(LLMError) as excinfo:
        manager.call([])
    assert "a:" in str(excinfo.value)
    assert "b:" in str(excinfo.value)


def test_empty_order_raises():
    manager = FallbackManager([], lambda pid: None)
    with pytest.raises(LLMError, match="no providers available"):
        manager.call([])


def test_fallback_provider_routes():
    from core.team.fallback import FallbackProvider

    good = FakeProvider(result="hello")
    manager = FallbackManager(["a"], lambda pid: good)
    provider = FallbackProvider(manager)
    assert provider.chat([]) == "hello"
    assert provider.last_provider == "a"


def test_temporary_retries_then_succeeds(monkeypatch):
    import core.team.fallback as module

    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    state = {"calls": 0}

    class Flaky(LLMProvider):
        id = "flaky"

        def chat(self, messages, **options):
            state["calls"] += 1
            if state["calls"] < 3:
                raise LLMError("429", status=429, kind="temporary")
            return "ok"

    said = []
    manager = module.FallbackManager(["a"], lambda pid: Flaky("k" * 32),
                                     notify=said.append, delays=(0.0, 0.0, 0.0))
    assert manager.call([]) == ("a", "ok")
    assert state["calls"] == 3
    assert len(said) == 2


def test_permanent_does_not_retry(monkeypatch):
    import core.team.fallback as module

    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    bad = FakeProvider(error=LLMError("401", status=401, kind="permanent"))
    good = FakeProvider(result="ok")
    manager = module.FallbackManager(["a", "b"], {"a": bad, "b": good}.get,
                                     delays=(0.0, 0.0))
    assert manager.call([]) == ("b", "ok")
    assert bad.calls == 1
