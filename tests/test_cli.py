from core.config import Config, load_config
from core.events import EventBus
from ui.cli import handle_command
from utils.helpers import get_version


def make():
    return Config(), EventBus(), []


def test_exit_stops_loop():
    cfg, bus, out = make()
    assert handle_command("/exit", cfg, bus, out.append) is False
    assert handle_command("/quit", cfg, bus, out.append) is False


def test_help_lists_commands():
    cfg, bus, out = make()
    assert handle_command("/help", cfg, bus, out.append) is True
    body = "\n".join(out)
    assert "/mode" in body
    assert "/projects" in body
    assert "/history" in body


def test_mode_show():
    cfg, bus, out = make()
    handle_command("/mode", cfg, bus, out.append)
    assert out == ["mode: confirm"]


def test_mode_set_and_persist(home):
    cfg, bus, out = make()
    events = []
    bus.on("mode_changed", lambda **kw: events.append(kw["mode"]))
    handle_command("/mode auto", cfg, bus, out.append)
    assert cfg.mode == "auto"
    assert load_config().mode == "auto"
    assert events == ["auto"]


def test_mode_invalid():
    cfg, bus, out = make()
    handle_command("/mode yolo", cfg, bus, out.append)
    assert cfg.mode == "confirm"
    assert "usage" in out[0]


def test_unknown_command():
    cfg, bus, out = make()
    assert handle_command("/nope", cfg, bus, out.append) is True
    assert "unknown command" in out[0]


def test_plain_text_runs_task(monkeypatch):
    import ui.run_view as run_view
    calls = []
    monkeypatch.setattr(run_view, "run_task",
                        lambda task, cfg, bus, echo, **kwargs: calls.append(task))
    cfg, bus, out = make()
    assert handle_command("write a calculator", cfg, bus, out.append) is True
    assert calls == ["write a calculator"]


def test_version_command():
    cfg, bus, out = make()
    handle_command("/version", cfg, bus, out.append)
    assert out == [get_version()]


def test_user_input_event():
    cfg, bus, out = make()
    got = []
    bus.on("user_input", lambda **kw: got.append(kw["text"]))
    handle_command("/help", cfg, bus, out.append)
    assert got == ["/help"]


def test_providers_delegates(monkeypatch):
    import ui.provider_picker as picker
    calls = []
    monkeypatch.setattr(picker, "handle", lambda arg, cfg, echo, **kwargs: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/providers search mistrl", cfg, bus, out.append)
    assert calls == ["search mistrl"]


def test_ask_delegates(monkeypatch):
    import ui.provider_picker as picker
    calls = []
    monkeypatch.setattr(picker, "ask",
                        lambda prompt, cfg, echo, ask_confirm=None: calls.append(prompt))
    cfg, bus, out = make()
    handle_command("/ask hello world", cfg, bus, out.append)
    assert calls == ["hello world"]


def test_ask_usage():
    cfg, bus, out = make()
    handle_command("/ask", cfg, bus, out.append)
    assert "usage" in out[0]


def test_project_commands_delegate(monkeypatch):
    import ui.project_picker as picker
    calls = []
    monkeypatch.setattr(picker, "handle",
                        lambda cmd, arg, cfg, echo, confirm=None: calls.append((cmd, arg)))
    cfg, bus, out = make()
    handle_command("/open calc", cfg, bus, out.append)
    handle_command("/projects", cfg, bus, out.append)
    handle_command("/export calc out.zip", cfg, bus, out.append)
    assert calls == [("open", "calc"), ("projects", ""), ("export", "calc out.zip")]


def test_run_splits_pasted_block(monkeypatch, home, capsys):
    import ui.cli as cli
    blocks = iter(["/mode auto\n/version"])

    def reader():
        try:
            return next(blocks)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr(cli, "_make_reader", lambda: reader)
    assert cli.run(Config(), EventBus()) == 0
    out = capsys.readouterr().out
    assert "mode: auto" in out
    assert get_version() in out


def test_run_stops_on_exit_inside_block(monkeypatch, home, capsys):
    import ui.cli as cli
    blocks = iter(["/version\n/exit\n/version"])

    def reader():
        try:
            return next(blocks)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr(cli, "_make_reader", lambda: reader)
    assert cli.run(Config(), EventBus()) == 0
    out = capsys.readouterr().out
    assert out.splitlines().count(get_version()) == 1


def test_deps_delegates(monkeypatch):
    import ui.deps_view as view
    calls = []
    monkeypatch.setattr(view, "handle",
                        lambda arg, cfg, echo, confirm=None: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/deps install rust", cfg, bus, out.append)
    assert calls == ["install rust"]


def test_github_delegates(monkeypatch):
    import ui.github_view as view
    calls = []
    monkeypatch.setattr(view, "handle",
                        lambda arg, cfg, echo, confirm=None: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/github whoami", cfg, bus, out.append)
    assert calls == ["whoami"]


def test_git_delegates(monkeypatch):
    import ui.git_view as view
    calls = []
    monkeypatch.setattr(view, "handle",
                        lambda arg, cfg, echo, confirm=None: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/git status", cfg, bus, out.append)
    assert calls == ["status"]


def test_provider_alias(monkeypatch):
    import ui.provider_picker as picker
    calls = []
    monkeypatch.setattr(picker, "handle", lambda arg, cfg, echo, **kwargs: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/provider add mistral", cfg, bus, out.append)
    assert calls == ["add mistral"]


def test_secrets_delegates(monkeypatch):
    import ui.secrets_view as view
    calls = []
    monkeypatch.setattr(view, "handle",
                        lambda arg, cfg, echo, confirm=None: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/secrets scan", cfg, bus, out.append)
    assert calls == ["scan"]


def test_lang_sets_and_persists(home):
    cfg, bus, out = make()
    handle_command("/lang en", cfg, bus, out.append)
    assert cfg.language == "en"
    assert load_config().language == "en"
    assert "lang: en" in out


def test_lang_usage():
    cfg, bus, out = make()
    handle_command("/lang klingon", cfg, bus, out.append)
    assert "usage" in out[0]


def test_iters_sets_and_persists(home):
    cfg, bus, out = make()
    handle_command("/iters 2", cfg, bus, out.append)
    assert cfg.max_iterations == 2
    assert load_config().max_iterations == 2
    assert "iters: 2" in out


def test_iters_usage():
    cfg, bus, out = make()
    handle_command("/iters 99", cfg, bus, out.append)
    assert "usage" in out[0]


def test_sandbox_delegates(monkeypatch):
    import ui.sandbox_view as view
    calls = []
    monkeypatch.setattr(view, "handle", lambda arg, cfg, echo: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/sandbox bwrap", cfg, bus, out.append)
    assert calls == ["bwrap"]


def test_skills_delegates(monkeypatch):
    import ui.skills_view as view
    calls = []
    monkeypatch.setattr(view, "handle", lambda arg, cfg, echo: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/skills on reason", cfg, bus, out.append)
    assert calls == ["on reason"]


def test_agents_delegates(monkeypatch):
    import ui.agent_picker as picker
    calls = []
    monkeypatch.setattr(picker, "handle", lambda arg, cfg, echo: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/agents", cfg, bus, out.append)
    assert calls == [""]


def test_update_delegates(monkeypatch):
    import ui.update_view as view
    calls = []
    monkeypatch.setattr(view, "handle",
                        lambda arg, cfg, echo, confirm=None: calls.append(arg))
    cfg, bus, out = make()
    handle_command("/update check", cfg, bus, out.append)
    assert calls == ["check"]


def test_language_alias(monkeypatch, home):
    cfg, bus, out = make()
    handle_command("/language en", cfg, bus, out.append)
    assert cfg.language == "en"


def test_langs_lists():
    cfg, bus, out = make()
    handle_command("/langs", cfg, bus, out.append)
    body = "\n".join(out)
    assert "ru" in body and "en" in body


def test_typo_suggests_command():
    cfg, bus, out = make()
    handle_command("/itert 1", cfg, bus, out.append)
    assert "/iters" in out[0]


def test_typo_suggests_projects():
    cfg, bus, out = make()
    handle_command("/project", cfg, bus, out.append)
    assert "/projects" in out[0]
