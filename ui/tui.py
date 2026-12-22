"""Full-screen interface: styled transcript, framed input, spinner, confirm gate."""

from __future__ import annotations

import logging
import os
import re
import textwrap
import threading
import time
from collections.abc import Callable

from core.config import Config
from core.events import EventBus
from utils.helpers import get_version

MAX_LINES = 4000
CONFIRM_TIMEOUT = 300.0
YES = ("y", "yes", "д", "да")
SPINNER = "|/-\\"
# Termux / Android terminals flash black on every full redraw.
# Keep ticker slow and only invalidate when the spinner glyph actually changes.
REFRESH = 0.55

_ANSI = re.compile(r"\x1b\[[0-9;]*[a-zA-Z]")
_SGR = re.compile(r"\x1b\[([0-9;]*)m")
_CODES = {
    "1": "bold", "3": "italic", "4": "underline",
    "30": "ansiblack", "31": "ansired", "32": "ansigreen", "33": "ansiyellow",
    "34": "ansiblue", "35": "ansimagenta", "36": "ansicyan", "37": "ansiwhite",
    "90": "ansibrightblack", "91": "ansired", "92": "ansigreen", "93": "ansiyellow",
    "94": "ansiblue", "95": "ansimagenta", "96": "ansicyan", "97": "ansiwhite",
}


def line_style(line: str) -> tuple[str, str]:
    """One style per line: our output colours whole lines, so this is faithful."""
    styles: list[str] = []
    for match in _SGR.finditer(line):
        for code in match.group(1).split(";"):
            name = _CODES.get(code)
            if name and name not in styles:
                styles.append(name)
    return " ".join(styles), _ANSI.sub("", line).replace("\t", "    ")


def clip(text: str, width: int) -> str:
    if width <= 0 or len(text) <= width:
        return text
    return text[: max(1, width - 1)] + "…"


class Transcript:
    """Bounded styled buffer; wrapped rows are cached so rendering stays cheap."""

    def __init__(self, limit: int = MAX_LINES) -> None:
        self.limit = limit
        self.offset = 0
        self._lines: list[str] = []
        self._styles: list[str] = []
        self._lock = threading.RLock()
        self._cache: list[tuple[str, str]] | None = None
        self._cache_width = -1

    def append(self, text: object) -> None:
        with self._lock:
            for raw in str(text).splitlines() or [""]:
                style, plain = line_style(raw)
                self._lines.append(plain)
                self._styles.append(style)
            if len(self._lines) > self.limit:
                drop = len(self._lines) - self.limit
                del self._lines[:drop]
                del self._styles[:drop]
            self.offset = 0
            self._cache = None

    def clear(self) -> None:
        with self._lock:
            self._lines.clear()
            self._styles.clear()
            self.offset = 0
            self._cache = None

    def _rows(self, width: int) -> list[tuple[str, str]]:
        with self._lock:
            if self._cache is not None and self._cache_width == width:
                return self._cache
            rows: list[tuple[str, str]] = []
            for style, line in zip(self._styles, self._lines, strict=False):
                if width <= 0 or len(line) <= width:
                    rows.append((style, line))
                    continue
                parts = textwrap.wrap(line, width=width, break_long_words=True,
                                      break_on_hyphens=False, drop_whitespace=False,
                                      replace_whitespace=False) or [""]
                rows.extend((style, part) for part in parts)
            self._cache = rows
            self._cache_width = width
            return rows

    def wrapped(self, width: int = 0) -> list[str]:
        return [text for _, text in self._rows(width)]

    def scroll(self, delta: int, height: int, width: int = 0) -> None:
        rows = self._rows(width)
        top = max(0, len(rows) - max(1, height))
        with self._lock:
            self.offset = max(0, min(top, self.offset + delta))

    def visible_styled(self, height: int, width: int = 0) -> list[tuple[str, str]]:
        rows = self._rows(width)
        end = len(rows) - self.offset
        return rows[max(0, end - max(1, height)):end]

    def visible(self, height: int, width: int = 0) -> list[str]:
        return [text for _, text in self.visible_styled(height, width)]

    def __len__(self) -> int:
        return len(self._lines)


class ConfirmGate:
    """Worker thread asks, UI thread answers. Timeout means 'no'."""

    def __init__(self) -> None:
        self.question = ""
        self.pending = False
        self._event = threading.Event()
        self._answer = False

    def ask(self, question: str) -> bool:
        self.question = question
        self.pending = True
        self._event.clear()
        answered = self._event.wait(timeout=CONFIRM_TIMEOUT)
        self.pending = False
        return answered and self._answer

    def answer(self, value: bool) -> None:
        self._answer = value
        self._event.set()


class KeyGate:
    """Collect one API key from the TUI input line. Never uses getpass/input."""

    def __init__(self) -> None:
        self.label = ""
        self.name = ""
        self.pending = False
        self._event = threading.Event()
        self._value: str | None = None

    def ask(self, name: str, label: str) -> str | None:
        self.name = name
        self.label = label
        self.pending = True
        self._value = None
        self._event.clear()
        answered = self._event.wait(timeout=CONFIRM_TIMEOUT)
        self.pending = False
        if not answered:
            return None
        return self._value

    def answer(self, value: str | None) -> None:
        self._value = value
        self._event.set()


class TranscriptLogHandler(logging.Handler):
    """Library logs must not write to stderr over a full-screen app."""

    def __init__(self, echo: Callable[[object], None]) -> None:
        super().__init__(level=logging.WARNING)
        self.echo = echo

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.echo(self.format(record))
        except Exception:
            self.handleError(record)


def header(cfg: Config) -> str:
    parts = [f"OzvyXCoderTeam v{get_version()}", f"mode: {cfg.mode}"]
    if cfg.provider:
        parts.append(f"{cfg.provider}/{cfg.model or 'default'}")
    if cfg.active_project:
        parts.append(f"project: {cfg.active_project}")
    return "  |  ".join(parts)


def fit_row(parts: list[tuple[str, str]], width: int) -> list[tuple[str, str]]:
    """Ни один фрагмент не длиннее окна: иначе курсор разъезжается и экран мигает."""
    if width <= 0 or sum(len(text) for _, text in parts) <= width:
        return parts
    plain = "".join(text for _, text in parts)
    style = parts[-1][0] if parts else ""
    chunks = textwrap.wrap(plain, width=width, break_long_words=True,
                           break_on_hyphens=False, drop_whitespace=False,
                           replace_whitespace=False) or [""]
    fitted: list[tuple[str, str]] = []
    for index, chunk in enumerate(chunks):
        if index:
            fitted.append(("", "\n"))
        fitted.append((style, chunk))
    return fitted


def home_fragments(cfg: Config, width: int) -> list[tuple[str, str]]:
    """Startup dashboard optimised for ~50-column phone terminals."""
    rows: list[list[tuple[str, str]]] = []

    def add(*parts: tuple[str, str]) -> None:
        rows.append(list(parts))

    def field(label: str, value: str) -> None:
        # Two-line layout when the value does not fit next to the label.
        label_w = min(10, max(6, width // 4))
        head = clip(f"  {label:<{label_w}}", width)
        rest = max(1, width - len(head))
        if len(value) <= rest:
            add(("class:d.key", head), ("class:d.val", value))
        else:
            add(("class:d.key", head.rstrip()))
            add(("class:d.val", "  " + clip(value, width - 2)))

    add(("class:d.title", "  OZVYX CODER TEAM"))
    add(("class:d.sub", "  агентная команда в терминале"))
    add(("", ""))
    field("провайдер", cfg.provider or "не настроен: /providers add")
    field("модель", cfg.model or "default")
    field("проект", cfg.active_project or "нет -> /projects")
    field("режим", f"{cfg.mode} / {cfg.max_iterations} iter")
    try:
        from core.skills.loader import load_skills
        skills = load_skills()
        field("скиллы", f"{len(cfg.skills)}/{len(skills)}")
    except Exception:
        field("скиллы", "—")
    add(("", ""))
    add(("class:d.head", "  команды"))
    add(("class:d.cmd", "  текст задачи  →  агенты"))
    add(("class:d.cmd", "  /help  /providers  /projects"))
    add(("class:d.cmd", "  /skills  /git  /mode"))
    add(("class:d.cmd", "  /lang  /iters  /key"))
    add(("", ""))
    add(("class:d.sub", clip("  Ctrl+C выход  Ctrl+L clear  PgUp/Dn", width)))

    out: list[tuple[str, str]] = []
    for index, parts in enumerate(rows):
        if index:
            out.append(("", "\n"))
        out.extend(fit_row(parts, width))
    return out


def build_layout(*, top, body, status, field):
    """The input widget itself must sit in the layout, or focus() rejects it."""
    from prompt_toolkit.layout import HSplit, Layout, Window

    return Layout(
        HSplit([
            Window(height=1, content=top, style="class:header"),
            Window(content=body, style="class:body"),
            Window(height=1, char="-", style="class:sep"),
            Window(height=1, content=status, style="class:status"),
            field,
        ]),
        focused_element=field,
    )


def run_tui(cfg: Config, bus: EventBus) -> int:
    from prompt_toolkit.application import Application
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import FormattedTextControl
    from prompt_toolkit.styles import Style
    from prompt_toolkit.widgets import TextArea

    from ui.cli import handle_command
    from ui.theme import ansi, configure

    configure(None, color=True)
    transcript = Transcript()
    gate = ConfirmGate()
    key_gate = KeyGate()
    state = {"busy": False, "started": 0.0, "stop": False}

    def echo(text: object) -> None:
        transcript.append(text)
        app.invalidate()

    def ensure_key_tui(name: str, label: str, *, interactive: bool | None = None) -> str | None:
        """TUI-safe key prompt: never getpass/input under full-screen renderer."""
        from core.config import get_key, set_key, validate_key

        existing = get_key(name)
        if existing:
            return existing
        echo(ansi(f"Нужен API-ключ для {label} ({name})", "bold yellow"))
        echo(ansi("Вставь ключ одной строкой и нажми Enter", "yellow"))
        echo(ansi("или напиши /cancel чтобы пропустить", "yellow"))
        value = key_gate.ask(name, label)
        if value is None:
            echo(ansi("ключ не введён — пропущено", "yellow"))
            return None
        error = validate_key(name, value)
        if error:
            echo(ansi(f"ключ отклонён: {error}", "bold red"))
            return None
        set_key(name, value)
        echo(ansi(f"ключ {name} сохранён", "bold green"))
        return value

    def width() -> int:
        try:
            return max(12, app.output.get_size().columns - 2)
        except (AttributeError, OSError):
            return 78

    def height() -> int:
        try:
            return max(3, app.output.get_size().rows - 8)
        except (AttributeError, OSError):
            return 20

    def body_fragments():
        if len(transcript) == 0:
            return home_fragments(cfg, width())
        rows = transcript.visible_styled(height(), width())
        out = []
        for index, (style, text) in enumerate(rows):
            if index:
                out.append(("", "\n"))
            out.append((style, text))
        return out

    def status_fragments():
        if key_gate.pending:
            return [("class:ask", clip(
                f"  ключ {key_gate.name}: вставь и Enter · /cancel пропуск", width()))]
        if gate.pending:
            return [("class:ask", clip("  ! " + gate.question, width()))]
        if state["busy"]:
            frame = SPINNER[int(time.monotonic() * 8) % len(SPINNER)]
            spent = int(time.monotonic() - state["started"])
            return [("class:work", f"  {frame} работаю · {spent}с · Ctrl+C выход")]
        return [("class:hint",
                 clip("  Enter: отправить | Up/Dn PgUp PgDn | Ctrl+L | Ctrl+C", width()))]

    body = FormattedTextControl(body_fragments)
    status = FormattedTextControl(status_fragments)
    top = FormattedTextControl(lambda: [("class:header", clip(" " + header(cfg), width()))])
    field = TextArea(height=3, prompt="", multiline=False, wrap_lines=True,
                     style="class:input", accept_handler=lambda buff: submit())

    def ask(question: str) -> bool:
        echo(ansi("! " + question, "bold yellow"))
        return gate.ask(question)

    def worker(text: str) -> None:
        try:
            handle_command(text, cfg, bus, echo, confirm=ask, animate=False,
                           ensure_key=ensure_key_tui)
        except Exception as exc:
            echo(ansi(f"error: {exc}", "bold red"))
        finally:
            state["busy"] = False
            app.invalidate()

    def _clean_lines(raw: str) -> list[str]:
        """Split paste, strip inline comments, drop empties. Mobile-friendly."""
        lines = []
        for part in raw.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            if " #" in part:
                part = part.split(" #", 1)[0]
            part = part.strip()
            if part:
                lines.append(part)
        return lines

    def submit() -> None:
        raw = field.text
        field.text = ""
        lines = _clean_lines(raw)
        if not lines:
            return
        text = lines[0]
        if len(lines) > 1:
            echo(ansi("(взята первая строка; остальные отброшены — вводи по одной)",
                      "yellow"))

        # Key capture has priority over normal commands
        if key_gate.pending:
            if text.lower() in ("/cancel", "cancel", "/skip", "skip"):
                echo(ansi("> /cancel", "bold cyan"))
                key_gate.answer(None)
                return
            echo(ansi("> ***", "bold cyan"))  # never echo the raw key
            key_gate.answer(text)
            return

        if gate.pending:
            echo(ansi("> " + text, "bold cyan"))
            gate.answer(text.lower() in YES)
            return

        echo(ansi("> " + text, "bold cyan"))
        if text in ("/exit", "/quit"):
            app.exit(result=0)
            return
        if state["busy"]:
            echo(ansi("задача уже выполняется, дождись окончания", "yellow"))
            return
        state["busy"] = True
        state["started"] = time.monotonic()
        threading.Thread(target=worker, args=(text,), daemon=True).start()

    bindings = KeyBindings()

    @bindings.add("enter")
    def _enter(event):
        submit()

    @bindings.add("c-c")
    @bindings.add("c-d")
    def _quit(event):
        event.app.exit(result=0)

    @bindings.add("c-l")
    def _clear(event):
        transcript.clear()

    def scroll(delta: int) -> None:
        transcript.scroll(delta, height(), width())
        app.invalidate()

    @bindings.add("pageup")
    @bindings.add("c-up")
    def _page_up(event):
        scroll(max(1, height() - 1))

    @bindings.add("pagedown")
    @bindings.add("c-down")
    def _page_down(event):
        scroll(-max(1, height() - 1))

    @bindings.add("up")
    @bindings.add("<scroll-up>")
    def _line_up(event):
        scroll(1)

    @bindings.add("down")
    @bindings.add("<scroll-down>")
    def _line_down(event):
        scroll(-1)

    @bindings.add("home")
    def _top(event):
        scroll(len(transcript) * 4 + 10000)

    @bindings.add("end")
    def _bottom(event):
        scroll(-len(transcript) * 4 - 10000)

    layout = build_layout(top=top, body=body, status=status, field=field)
    style = Style.from_dict({
        "header": "bg:#1e293b #e2e8f0 bold",
        "body": "#cbd5e1",
        "sep": "#334155",
        "status": "#64748b",
        "hint": "#64748b",
        "work": "#38bdf8 bold",
        "ask": "#fbbf24 bold",
        "input": "bg:#0d1117 #f8fafc",
        "d.title": "#7dd3fc bold",
        "d.sub": "#64748b",
        "d.key": "#38bdf8",
        "d.val": "#e2e8f0",
        "d.head": "#fbbf24 bold",
        "d.cmd": "#a5b4fc",
    })
    app = Application(layout=layout, key_bindings=bindings, style=style,
                      full_screen=True,
                      mouse_support=bool(os.environ.get("OZVYX_MOUSE")))

    def ticker() -> None:
        last_frame = -1
        while not state["stop"]:
            if state["busy"]:
                frame = int(time.monotonic() * 8) % len(SPINNER)
                if frame != last_frame:
                    last_frame = frame
                    app.invalidate()
            else:
                last_frame = -1
            time.sleep(REFRESH)

    threading.Thread(target=ticker, daemon=True).start()
    root = logging.getLogger()
    saved = [(handler, handler.level) for handler in root.handlers]
    for handler in root.handlers:
        handler.setLevel(logging.CRITICAL + 1)
    bridge = TranscriptLogHandler(echo)
    root.addHandler(bridge)
    try:
        return app.run() or 0
    finally:
        state["stop"] = True
        root.removeHandler(bridge)
        for handler, level in saved:
            handler.setLevel(level)
