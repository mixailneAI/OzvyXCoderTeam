import pytest

from core.llm_providers.base import LLMProvider
from subagents.base import SubAgent, parse_json_reply
from subagents.coder import CoderAgent


class RecordingProvider(LLMProvider):
    id = "rec"

    def __init__(self, reply='{"ok": true}'):
        super().__init__("k" * 32)
        self.reply = reply
        self.messages = None

    def chat(self, messages, **options):
        self.messages = messages
        return self.reply


@pytest.mark.parametrize(("text", "expected"), [
    ('{"a": 1}', {"a": 1}),
    ('```json\n{"a": 2}\n```', {"a": 2}),
    ('prose {"a": 3} tail', {"a": 3}),
    ("no json", {}),
    ("[1,2]", {}),
    ("{broken", {}),
])
def test_parse_json_reply(text, expected):
    assert parse_json_reply(text) == expected


def test_run_injects_prompt_and_context():
    provider = RecordingProvider()
    result = CoderAgent(provider).run("write calc", {"language": "python"})
    assert provider.messages[0]["role"] == "system"
    assert provider.messages[0]["content"] == CoderAgent.system_prompt
    assert "write calc" in provider.messages[1]["content"]
    assert "python" in provider.messages[1]["content"]
    assert result.agent == "coder"
    assert result.data == {"ok": True}


def test_run_without_context():
    provider = RecordingProvider('{"x": 1}')
    result = SubAgent(provider).run("task")
    assert provider.messages[1]["content"] == "task"
    assert result.data == {"x": 1}


def test_non_json_reply_keeps_text():
    provider = RecordingProvider("plain answer")
    result = CoderAgent(provider).run("task")
    assert result.text == "plain answer"
    assert result.data == {}
