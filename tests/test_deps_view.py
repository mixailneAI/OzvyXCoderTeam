from core import deps
from core.config import Config
from ui import deps_view


def test_status_lists_tools(home):
    out = []
    deps_view.handle("", Config(), out.append)
    body = "\n".join(out)
    assert "platform:" in body
    for name in deps.TOOLS:
        assert name in body


def test_usage(home):
    out = []
    deps_view.handle("frobnicate", Config(), out.append)
    assert "usage" in out[0]


def test_install_auto_no_confirm(home, monkeypatch):
    asked = []
    monkeypatch.setattr(deps, "ensure_tool",
                        lambda name, confirm=None: deps.Provision(name, True))
    out = []
    deps_view.handle("install rust", Config(mode="auto"), out.append,
                     confirm=lambda message: asked.append(message) or True)
    assert asked == []
    assert "rust: ok" in "\n".join(out)


def test_install_confirm_asks(home, monkeypatch):
    asked = []

    def fake_ensure(name, confirm=None):
        if confirm is not None:
            confirm("install?")
        return deps.Provision(name, False)

    monkeypatch.setattr(deps, "ensure_tool", fake_ensure)
    out = []
    deps_view.handle("install rust", Config(mode="confirm"), out.append,
                     confirm=lambda message: asked.append(message) or False)
    assert asked
    assert "rust: failed" in "\n".join(out)
