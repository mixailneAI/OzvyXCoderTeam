import pytest

from core import config as cfgmod
from core.llm_providers.base import LLMProvider
from core.team.agent_registry import AGENTS, AgentRegistry, get_lead, set_lead
from prompts.subagent_prompts import AGENT_PROMPTS


class DummyProvider(LLMProvider):
    id = "dummy"

    def chat(self, messages, **options):
        return "{}"


def make_registry():
    return AgentRegistry(DummyProvider("k" * 32))


def test_registry_matches_prompts():
    assert set(AGENTS) == set(AGENT_PROMPTS)


def test_get_returns_cached_instance():
    registry = make_registry()
    first = registry.get("coder")
    assert first is registry.get("coder")
    assert first.name == "coder"
    assert first.system_prompt == AGENT_PROMPTS["coder"]


def test_unknown_agent():
    with pytest.raises(KeyError):
        make_registry().get("nope")


def test_names_sorted():
    assert make_registry().names() == sorted(AGENTS)


def test_lead_roundtrip(home):
    assert get_lead() == ""
    set_lead("mistral")
    assert get_lead() == "mistral"
    assert cfgmod.load_config().provider == "mistral"


def test_skills_applied_to_prompt():
    from core.skills.base import Skill

    skill = Skill(name="x", description="d", system_prompt="EXTRA RULE")
    registry = AgentRegistry(DummyProvider("k" * 32), skills=[skill])
    agent = registry.get("coder")
    assert agent.system_prompt.startswith(AGENT_PROMPTS["coder"])
    assert "EXTRA RULE" in agent.system_prompt


def test_no_skills_keeps_prompt():
    registry = AgentRegistry(DummyProvider("k" * 32))
    assert registry.get("coder").system_prompt == AGENT_PROMPTS["coder"]
