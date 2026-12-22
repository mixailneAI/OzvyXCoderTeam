from core import config as cfgmod
from core.config import Config
from ui import skills_view as view


def test_lists_builtins(home):
    from core.skills.loader import load_skills

    out = []
    view.handle("", Config(), out.append)
    body = "\n".join(out)
    assert str(len(load_skills())) in body
    assert "agent_switch" in body


def test_every_spec_skill_inspectable(home):
    for name in ("research", "reason", "analyze", "mcp", "agent_switch", "github_ops"):
        out = []
        view.handle(name, Config(), out.append)
        assert name in "\n".join(out), name


def test_detail(home):
    out = []
    view.handle("research", Config(), out.append)
    body = "\n".join(out)
    assert "web_search" in body
    assert "active: no" in body


def test_mcp_detail_says_v2(home):
    out = []
    view.handle("mcp", Config(), out.append)
    assert "v2.0" in "\n".join(out)


def test_unknown_skill(home):
    out = []
    view.handle("nope", Config(), out.append)
    assert "nope" in out[0]


def test_on_persists(home):
    cfg = Config()
    out = []
    view.handle("on reason", cfg, out.append)
    assert cfg.skills == ["reason"]
    assert cfgmod.load_config().skills == ["reason"]


def test_on_is_idempotent(home):
    cfg = Config()
    out = []
    view.handle("on reason", cfg, out.append)
    view.handle("on reason", cfg, out.append)
    assert cfg.skills == ["reason"]


def test_off_removes(home):
    cfg = Config()
    out = []
    view.handle("on reason", cfg, out.append)
    view.handle("off reason", cfg, out.append)
    assert cfg.skills == []
    assert cfgmod.load_config().skills == []


def test_on_unknown(home):
    cfg = Config()
    out = []
    view.handle("on nope", cfg, out.append)
    assert cfg.skills == []


def test_active_marked(home):
    cfg = Config()
    out = []
    view.handle("on reason", cfg, out.append)
    out.clear()
    view.handle("", cfg, out.append)
    assert any(line.strip().startswith("* reason") for line in out)


def test_usage(home):
    out = []
    view.handle("on reason extra", Config(), out.append)
    assert "usage" in out[0]


def test_active_visible_beyond_limit(home):
    """Включённый скилл обязан быть виден даже за пределами лимита списка."""
    cfg = Config()
    out = []
    view.handle("on typescript-core", cfg, out.append)
    out.clear()
    view.handle("", cfg, out.append)
    assert any(line.strip().startswith("* typescript-core") for line in out)


def test_active_command_lists_enabled(home):
    cfg = Config()
    out = []
    view.handle("on reason", cfg, out.append)
    out.clear()
    view.handle("active", cfg, out.append)
    body = "\n".join(out)
    assert "reason" in body
    assert "algorithm-design" not in body


def test_active_command_empty(home):
    out = []
    view.handle("active", Config(), out.append)
    assert "нет включённых" in out[0]
