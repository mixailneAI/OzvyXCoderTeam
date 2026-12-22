"""Stage progress: one line per stage, animated dots on a TTY."""

from __future__ import annotations

import itertools
import sys
import threading
from collections.abc import Callable

from core.events import EventBus
from ui.theme import ansi, styled

LABELS = {
    "ru": {
        "analyze": "анализирую задачу",
        "write": "пишу код",
        "test": "тестирую",
        "fix": "исправляю",
        "review": "проверяю",
        "ready": "проект готов — проверяйте",
        "failed": "не готов",
        "clarify": "нужно уточнение",
    },
    "en": {
        "analyze": "analysing the task",
        "write": "writing code",
        "test": "testing",
        "fix": "fixing",
        "review": "reviewing",
        "ready": "project ready — please verify",
        "failed": "not ready",
        "clarify": "needs clarification",
    },
}

_AGENT_STAGE = {
    "coder": "write",
    "fixer": "fix",
    "tester": "test",
    "reviewer": "review",
}


class StagePanel:
    """Renders team events as stages; other output is printed between stages."""

    def __init__(self, bus: EventBus, *, echo: Callable[[str], None] = print,
                 language: str = "ru", enabled: bool | None = None,
                 interval: float = 0.35) -> None:
        self.bus = bus
        self.echo = echo
        self.labels = LABELS.get(language, LABELS["en"])
        self.enabled = sys.stdout.isatty() if enabled is None else enabled
        self.interval = interval
        self._label = ""
        self._width = 0
        self._dirty = False
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._offs: list[Callable[[], None]] = []

    def __enter__(self) -> StagePanel:
        self._offs = [
            self.bus.on("task_start", self._on_task),
            self.bus.on("agent_start", self._on_agent),
            self.bus.on("tests_start", self._on_tests),
            self.bus.on("task_done", self._on_done),
        ]
        if self.enabled:
            self._thread = threading.Thread(target=self._spin, daemon=True)
            self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> bool:
        for off in self._offs:
            off()
        self._offs = []
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        with self._lock:
            self._finish()
        return False

    def write(self, message: str) -> None:
        """Print a message without tearing the animated line."""
        with self._lock:
            self._clear()
            self.echo(message)

    def _spin(self) -> None:
        dots = itertools.cycle((".", "..", "..."))
        while not self._stop.is_set():
            with self._lock:
                if self._label:
                    tail = next(dots)
                    plain = f"{self._label} {tail}"
                    self._width = max(self._width, len(plain))
                    pad = " " * (self._width - len(plain))
                    sys.stdout.write("\r" + ansi(self._label, "cyan") + " " + tail + pad)
                    sys.stdout.flush()
                    self._dirty = True
            self._stop.wait(self.interval)

    def _clear(self) -> None:
        if self._dirty:
            sys.stdout.write("\r" + " " * self._width + "\r")
            sys.stdout.flush()
            self._dirty = False

    def _finish(self) -> None:
        if self._dirty:
            line = f"{self._label} ..."
            pad = " " * max(0, self._width - len(line))
            sys.stdout.write("\r" + ansi(self._label, "cyan") + " ..." + pad + "\n")
            sys.stdout.flush()
            self._dirty = False

    def _stage(self, key: str) -> None:
        label = self.labels[key]
        with self._lock:
            if label == self._label:
                return
            self._finish()
            self._label = label
            self._width = 0
            if not self.enabled:
                self.echo(ansi(f"{label} ...", "cyan"))

    def _on_task(self, **data: object) -> None:
        self._stage("analyze")

    def _on_agent(self, **data: object) -> None:
        self._stage(_AGENT_STAGE.get(str(data.get("agent", "")), "analyze"))

    def _on_tests(self, **data: object) -> None:
        self._stage("test")

    def _on_done(self, **data: object) -> None:
        verdict = str(data.get("verdict"))
        with self._lock:
            self._finish()
            self._label = ""
        if verdict == "SHIP":
            self.echo(styled(self.labels["ready"], "bold green"))
        elif verdict == "CLARIFY":
            self.echo(styled(self.labels["clarify"], "bold yellow"))
        else:
            self.echo(styled(f"{self.labels['failed']}: {verdict}", "bold red"))
