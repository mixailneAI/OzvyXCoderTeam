from core.llm_providers.base import LLMError, LLMProvider
from core.team.agent_registry import AgentRegistry
from core.team.dispatcher import AgentTask, run_parallel


class EchoProvider(LLMProvider):
    id = "echo"

    def chat(self, messages, **options):
        return '{"echo": "' + messages[1]["content"] + '"}'


class BoomProvider(LLMProvider):
    id = "boom"

    def chat(self, messages, **options):
        raise LLMError("provider down")


def test_parallel_keeps_order():
    registry = AgentRegistry(EchoProvider("k" * 32))
    tasks = [AgentTask("coder", "one"), AgentTask("reviewer", "two"), AgentTask("coder", "three")]
    results = run_parallel(tasks, registry)
    assert [item.agent for item in results] == ["coder", "reviewer", "coder"]
    assert results[0].data == {"echo": "one"}
    assert results[2].data == {"echo": "three"}


def test_empty_tasks():
    assert run_parallel([], AgentRegistry(EchoProvider("k" * 32))) == []


def test_error_isolated():
    registry = AgentRegistry(BoomProvider("k" * 32))
    results = run_parallel([AgentTask("coder", "x"), AgentTask("fixer", "y")], registry)
    assert len(results) == 2
    assert all("error:" in item.text for item in results)
    assert all(item.data == {} for item in results)
