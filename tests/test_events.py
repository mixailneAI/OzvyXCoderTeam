import threading

from core.events import WILDCARD, EventBus


def test_emit_delivers_payload_and_event_name():
    bus = EventBus()
    got = []
    bus.on("x", lambda **kw: got.append(kw))
    bus.emit("x", a=1)
    assert got == [{"event": "x", "a": 1}]


def test_wildcard_receives_all():
    bus = EventBus()
    got = []
    bus.on(WILDCARD, lambda **kw: got.append(kw["event"]))
    bus.emit("a")
    bus.emit("b")
    assert got == ["a", "b"]


def test_unsubscribe():
    bus = EventBus()
    got = []
    off = bus.on("x", lambda **kw: got.append(kw))
    bus.emit("x")
    off()
    off()  # idempotent
    bus.emit("x")
    assert len(got) == 1


def test_handler_error_isolated(caplog):
    bus = EventBus()
    got = []

    def bad(**kw):
        raise RuntimeError("boom")

    bus.on("x", bad)
    bus.on("x", lambda **kw: got.append(kw))
    bus.emit("x")
    assert len(got) == 1
    assert "event handler failed" in caplog.text


def test_threaded_emit():
    bus = EventBus()
    got = []
    bus.on("x", lambda **kw: got.append(kw))
    threads = [threading.Thread(target=lambda: [bus.emit("x") for _ in range(100)])
               for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(got) == 800
