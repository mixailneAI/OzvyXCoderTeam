import pytest

from ui import theme


@pytest.fixture(autouse=True)
def _reset_theme():
    yield
    theme.configure(None, color=False)


def test_plain_when_color_disabled():
    theme.configure(None, color=False)
    assert theme.styled("x", "bold red") == "x"
    assert theme.ansi("x", "bold red") == "x"


def test_ansi_without_console():
    theme.configure(None, color=True)
    out = theme.ansi("x", "bold red")
    assert out.startswith("\x1b[")
    assert out.endswith("\x1b[0m")
    assert "31" in out


def test_unknown_style_is_plain():
    theme.configure(None, color=True)
    assert theme.ansi("x", "nonsense") == "x"


def test_no_style_is_plain():
    theme.configure(None, color=True)
    assert theme.styled("x") == "x"


def test_rich_text_when_console_configured():
    rich = pytest.importorskip("rich")
    theme.configure(rich.console.Console(), color=True)
    value = theme.styled("x", "bold green")
    assert isinstance(value, rich.text.Text)


def test_prompt_string_is_always_str():
    rich = pytest.importorskip("rich")
    theme.configure(rich.console.Console(), color=True)
    assert isinstance(theme.ansi("y/n?", "bold yellow"), str)
