from core.config import Config
from core.team.agent_registry import AGENTS
from ui import agent_picker


def test_lists_all_agents(home):
    out = []
    agent_picker.handle("", Config(), out.append)
    body = "\n".join(out)
    for name in AGENTS:
        assert name in body


def test_shows_lead(home):
    from core import config as cfgmod

    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral", model="codestral-latest")
    cfgmod.save_config(cfg)
    out = []
    agent_picker.handle("", cfg, out.append)
    body = "\n".join(out)
    assert "mistral" in body
    assert "codestral-latest" in body


def test_role_extracted():
    assert "CoderAgent" in agent_picker.role_of(AGENTS["coder"])
