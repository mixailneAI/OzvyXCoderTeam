from prompts.base_rules import BASE_RULES
from prompts.reviewer import SYSTEM_PROMPT as REVIEWER_PROMPT
from prompts.subagent_prompts import AGENT_PROMPTS


def test_base_rules_cover_protocol():
    for marker in ("Disagree", "gates", "Anti-slop", "JSON", "TODO"):
        assert marker in BASE_RULES


def test_every_agent_has_prompt():
    assert set(AGENT_PROMPTS) == {
        "coder", "tester", "fixer", "researcher",
        "file_manager", "github", "reviewer", "switcher",
    }


def test_rules_injected_everywhere():
    for name, prompt in AGENT_PROMPTS.items():
        assert prompt.startswith(BASE_RULES), name
        assert len(prompt) > len(BASE_RULES), name


def test_reviewer_verdicts_present():
    for verdict in ("SHIP", "FIX FIRST", "DO NOT SHIP"):
        assert verdict in REVIEWER_PROMPT


def test_github_prompt_forbids_credentials():
    prompt = AGENT_PROMPTS["github"]
    assert "never see, request or output tokens" in prompt
