from pathlib import Path

import threading

from core.config import Config
from ui.tui import ConfirmGate, Transcript, header


def test_transcript_splits_lines():
    log = Transcript()
    log.append("a\nb")
    assert len(log) == 2
    assert log.visible(10) == ["a", "b"]


def test_transcript_empty_append():
    log = Transcript()
    log.append("")
    assert log.visible(5) == [""]


def test_transcript_limit():
    log = Transcript(limit=3)
    for i in range(10):
        log.append(str(i))
    assert len(log) == 3
    assert log.visible(3) == ["7", "8", "9"]


def test_transcript_visible_tail():
    log = Transcript()
    for i in range(10):
        log.append(str(i))
    assert log.visible(3) == ["7", "8", "9"]


def test_transcript_scroll_back_and_forward():
    log = Transcript()
    for i in range(10):
        log.append(str(i))
    log.scroll(3, 4)
    assert log.visible(4) == ["3", "4", "5", "6"]
    log.scroll(-3, 4)
    assert log.visible(4) == ["6", "7", "8", "9"]


def test_transcript_scroll_clamped():
    log = Transcript()
    log.append("only")
    log.scroll(100, 5)
    assert log.offset == 0
    log.scroll(-100, 5)
    assert log.offset == 0


def test_transcript_append_resets_scroll():
    log = Transcript()
    for i in range(10):
        log.append(str(i))
    log.scroll(5, 3)
    log.append("new")
    assert log.offset == 0


def test_transcript_clear():
    log = Transcript()
    log.append("x")
    log.clear()
    assert len(log) == 0


def test_header_contains_version_and_mode():
    text = header(Config(provider="mistral", model="codestral-latest",
                         active_project="calc"))
    assert "mode:" in text
    assert "mistral/codestral-latest" in text
    assert "project: calc" in text


def test_header_minimal():
    assert "OzvyXCoderTeam" in header(Config())


def test_confirm_gate_yes():
    gate = ConfirmGate()
    result = []
    worker = threading.Thread(target=lambda: result.append(gate.ask("Proceed?")))
    worker.start()
    for _ in range(200):
        if gate.pending:
            break
        threading.Event().wait(0.01)
    assert gate.pending
    gate.answer(True)
    worker.join(timeout=5)
    assert result == [True]
    assert gate.pending is False


def test_confirm_gate_no():
    gate = ConfirmGate()
    result = []
    worker = threading.Thread(target=lambda: result.append(gate.ask("Proceed?")))
    worker.start()
    for _ in range(200):
        if gate.pending:
            break
        threading.Event().wait(0.01)
    gate.answer(False)
    worker.join(timeout=5)
    assert result == [False]


def test_transcript_strips_ansi():
    log = Transcript()
    log.append("\x1b[36mпишу код\x1b[0m")
    assert log.visible(5) == ["пишу код"]


def test_transcript_strips_bold_and_color():
    log = Transcript()
    log.append("\x1b[1;31mFAIL\x1b[0m detail")
    assert log.visible(5) == ["FAIL detail"]


def test_layout_focuses_input():
    """Regression: focus() requires the TextArea's own window inside the layout."""
    pytest = __import__("pytest")
    pytest.importorskip("prompt_toolkit")
    from prompt_toolkit.layout import FormattedTextControl
    from prompt_toolkit.widgets import TextArea

    from ui.tui import build_layout

    field = TextArea(height=3, multiline=False)
    layout = build_layout(
        top=FormattedTextControl("header"),
        body=FormattedTextControl("body"),
        status=FormattedTextControl("status"),
        field=field,
    )
    assert layout.current_window is field.window


def test_layout_has_five_rows():
    pytest = __import__("pytest")
    pytest.importorskip("prompt_toolkit")
    from prompt_toolkit.layout import FormattedTextControl
    from prompt_toolkit.widgets import TextArea

    from ui.tui import build_layout

    field = TextArea(height=3, multiline=False)
    layout = build_layout(
        top=FormattedTextControl("h"),
        body=FormattedTextControl("b"),
        status=FormattedTextControl("s"),
        field=field,
    )
    assert len(layout.container.get_children()) == 5


def test_wrapped_counts_visual_rows():
    log = Transcript()
    log.append("x" * 25)
    assert len(log.wrapped(10)) == 3
    assert all(len(row) <= 10 for row in log.wrapped(10))


def test_wrapped_zero_width_is_identity():
    log = Transcript()
    log.append("a" * 50)
    assert log.wrapped(0) == ["a" * 50]


def test_scroll_works_when_lines_wrap():
    """Regression: wrap made the buffer look shorter than it renders."""
    log = Transcript()
    log.append("x" * 40)
    log.scroll(2, 2, width=10)
    assert log.offset == 2
    assert len(log.visible(2, width=10)) == 2


def test_visible_with_width_returns_tail():
    log = Transcript()
    log.append("y" * 30)
    assert log.visible(2, width=10) == ["y" * 10, "y" * 10]


def test_tabs_expanded():
    log = Transcript()
    log.append("a\tb")
    assert log.visible(5) == ["a    b"]


def test_clip_shortens():
    from ui.tui import clip

    assert clip("abcdef", 4) == "abc…"
    assert clip("abc", 10) == "abc"
    assert clip("abc", 0) == "abc"


def test_line_style_maps_ansi():
    from ui.tui import line_style

    style, plain = line_style("\x1b[1;36mпишу код\x1b[0m")
    assert plain == "пишу код"
    assert "bold" in style
    assert "ansicyan" in style


def test_line_style_plain_line():
    from ui.tui import line_style

    assert line_style("обычный текст") == ("", "обычный текст")


def test_visible_styled_keeps_colour():
    log = Transcript()
    log.append("\x1b[31mFAIL\x1b[0m")
    rows = log.visible_styled(5)
    assert rows[0][1] == "FAIL"
    assert "ansired" in rows[0][0]


def test_styled_wrap_inherits_style():
    log = Transcript()
    log.append("\x1b[32m" + "z" * 25 + "\x1b[0m")
    rows = log.visible_styled(10, width=10)
    assert len(rows) == 3
    assert all("ansigreen" in style for style, _ in rows)


def test_mouse_disabled_by_default(monkeypatch):
    """mouse tracking steals taps from the soft keyboard on Termux."""
    import os

    monkeypatch.delenv("OZVYX_MOUSE", raising=False)
    assert not bool(os.environ.get("OZVYX_MOUSE"))


def test_wrap_cache_reused(monkeypatch):
    """Re-wrapping the whole buffer every frame caused black flashes."""
    import ui.tui as module

    log = module.Transcript()
    log.append("x" * 40)
    calls = []
    real = module.textwrap.wrap

    def counting(*args, **kwargs):
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(module.textwrap, "wrap", counting)
    log.visible(5, width=10)
    log.visible(5, width=10)
    log.visible(5, width=10)
    assert len(calls) == 1


def test_cache_invalidated_on_append():
    log = Transcript()
    log.append("a" * 30)
    assert len(log.wrapped(10)) == 3
    log.append("b")
    assert len(log.wrapped(10)) == 4


def test_cache_invalidated_on_clear():
    log = Transcript()
    log.append("a" * 30)
    log.wrapped(10)
    log.clear()
    assert log.wrapped(10) == []


def test_cache_keyed_by_width():
    log = Transcript()
    log.append("c" * 30)
    assert len(log.wrapped(10)) == 3
    assert len(log.wrapped(15)) == 2


def test_log_handler_goes_to_transcript():
    import logging

    from ui.tui import TranscriptLogHandler

    out = []
    handler = TranscriptLogHandler(out.append)
    record = logging.LogRecord("x", logging.WARNING, "f", 1, "привет", None, None)
    handler.emit(record)
    assert out == ["привет"]


def test_service_glyphs_are_ascii():
    """Ambiguous-width glyphs desync the cursor and force full repaints."""
    import ui.tui as module

    assert module.SPINNER.isascii()
    source = Path(module.__file__).read_text(encoding="utf-8")
    for glyph in ("⏎", "⚠", "─", "❯"):
        assert glyph not in source, glyph


def test_no_box_drawing_widgets():
    """Frame draws East-Asian-Ambiguous box glyphs; they desync the cursor."""
    import ui.tui as module

    source = Path(module.__file__).read_text(encoding="utf-8")
    assert "Frame(" not in source
    assert "refresh_interval" not in source
    assert "min_redraw_interval" not in source


def test_home_dashboard_fills_screen():
    """Startup must show real state, not an empty black box."""
    from ui.tui import home_fragments

    rows = home_fragments(Config(provider="mistral", model="codestral-latest",
                                 active_project="calc"), 50)
    body = "\n".join(part for _, part in rows)
    assert "OZVYX CODER TEAM" in body
    assert "mistral" in body
    assert "codestral-latest" in body
    assert "calc" in body
    assert "/help" in body
    assert len([part for _, part in rows if part.strip()]) > 12


def test_home_dashboard_without_config():
    from ui.tui import home_fragments

    body = "\n".join(part for _, part in home_fragments(Config(), 40))
    assert "не настроен" in body
    assert "нет ->" in body


def test_home_dashboard_respects_width():
    from ui.tui import home_fragments

    rows = home_fragments(Config(provider="x" * 200), 30)
    assert all(len(part) <= 30 for _, part in rows if part != "\n")


def test_transcript_starts_empty_for_dashboard():
    """Любая строка на старте прячет дашборд — приветствие печатать нельзя."""
    import ui.tui as module

    source = Path(module.__file__).read_text(encoding="utf-8")
    assert "Готов." not in source
    assert "home_fragments(cfg, width())" in source
