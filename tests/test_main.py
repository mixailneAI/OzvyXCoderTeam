import main
from utils.helpers import get_version


def test_version_flag(capsys):
    assert main.main(["--version"]) == 0
    assert get_version() in capsys.readouterr().out


def test_help_flag(capsys):
    assert main.main(["--help"]) == 0
    assert "usage" in capsys.readouterr().out


def test_no_update_skips_check(monkeypatch, home):
    import ui.update_view as view

    calls = []
    monkeypatch.setattr(view, "offer", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(main, "run", lambda cfg, bus: 0)
    assert main.main(["--no-update"]) == 0
    assert calls == []


def test_update_offered_by_default(monkeypatch, home):
    import ui.update_view as view

    calls = []
    monkeypatch.setattr(view, "offer", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(main, "run", lambda cfg, bus: 0)
    assert main.main([]) == 0
    assert calls == [1]


def test_auto_update_disabled(monkeypatch, home):
    import ui.update_view as view
    from core import config as cfgmod

    cfgmod.save_config(cfgmod.Config(auto_update=False))
    calls = []
    monkeypatch.setattr(view, "offer", lambda *a, **k: calls.append(1))
    monkeypatch.setattr(main, "run", lambda cfg, bus: 0)
    assert main.main([]) == 0
    assert calls == []
