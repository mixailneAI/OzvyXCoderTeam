from core.events import EventBus
from ui.live_panel import StagePanel


def run_events(language="ru"):
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, language=language, enabled=False):
        bus.emit("task_start", task="calc")
        bus.emit("agent_start", agent="coder")
        bus.emit("tests_start", paths=["test_a.py"])
        bus.emit("agent_start", agent="fixer")
        bus.emit("agent_done", agent="fixer")
        bus.emit("agent_start", agent="reviewer")
        bus.emit("task_done", verdict="SHIP")
    return "\n".join(str(line) for line in out)


def test_russian_stages():
    body = run_events("ru")
    for marker in ("анализирую задачу ...", "пишу код ...", "тестирую ...",
                   "исправляю ...", "проверяю ...", "проект готов"):
        assert marker in body, marker


def test_english_stages():
    body = run_events("en")
    assert "writing code ..." in body
    assert "project ready" in body


def test_failure_verdict():
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, enabled=False):
        bus.emit("task_start", task="x")
        bus.emit("task_done", verdict="DO NOT SHIP")
    body = "\n".join(out)
    assert "не готов" in body
    assert "DO NOT SHIP" in body


def test_same_stage_not_repeated():
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, enabled=False):
        bus.emit("agent_start", agent="coder")
        bus.emit("agent_start", agent="coder")
    assert len(out) == 1


def test_write_passes_through():
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, enabled=False) as panel:
        panel.write("FAIL detail")
    assert "FAIL detail" in out


def test_unsubscribes_on_exit():
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, enabled=False):
        bus.emit("agent_start", agent="coder")
    assert out
    out.clear()
    bus.emit("agent_start", agent="fixer")
    assert out == []


def test_clarify_is_not_failure():
    bus = EventBus()
    out = []
    with StagePanel(bus, echo=out.append, enabled=False):
        bus.emit("task_start", task="привет")
        bus.emit("task_done", verdict="CLARIFY")
    body = "\n".join(str(line) for line in out)
    assert "нужно уточнение" in body
    assert "не готов" not in body
