from core.config import Config
from core.events import EventBus
from core.history import history
from core.team.team_lead import TeamLead
from core.workspace import workspace
from subagents.base import AgentResult

CODE = {"files": [{"path": "main.py", "content": "print('hi')\n"}],
        "smoke_tests": [{"path": "test_main.py", "content": "print('ok')\n"}]}
BAD = {"files": [{"path": "main.py", "content": "print('hi')\n"}],
       "smoke_tests": [{"path": "test_main.py", "content": "raise SystemExit(1)\n"}]}
FIXED = {"files": [{"path": "test_main.py", "content": "print('ok')\n"}]}
SHIP = {"verdict": "SHIP", "summary": "clean"}
FIX_FIRST = {"verdict": "FIX FIRST", "summary": "needs work", "issues": []}
REJECT = {"verdict": "DO NOT SHIP", "summary": "wrong approach"}


class ScriptedAgent:
    def __init__(self, name, replies):
        self.name = name
        self.replies = replies
        self.calls = 0

    def run(self, task, context=None):
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return AgentResult(agent=self.name, text=str(reply.get("summary", "")), data=reply)


class FakeRegistry:
    def __init__(self, scripts):
        self.provider = object()
        self.agents = {name: ScriptedAgent(name, replies) for name, replies in scripts.items()}

    def get(self, name):
        return self.agents[name]


def make_lead(scripts, mode="auto", confirm=None):
    workspace.create("calc")
    cfg = Config(active_project="calc", mode=mode)
    out = []
    lead = TeamLead(FakeRegistry(scripts), cfg, EventBus(), confirm=confirm, echo=out.append)
    return lead, out


def test_ship_flow(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [SHIP]})
    result = lead.run("write calc")
    assert result.shipped
    assert result.iterations == 1
    assert "main.py" in result.files
    assert (workspace.project_dir("calc") / "main.py").is_file()


def test_fix_then_ship(home):
    lead, out = make_lead({"coder": [BAD], "tester": [{"summary": "exit 1"}],
                           "fixer": [FIXED], "reviewer": [SHIP]})
    result = lead.run("task")
    assert result.shipped
    assert result.iterations == 2
    assert any("FAIL" in line for line in out)


def test_review_fix_then_ship(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [FIX_FIRST, SHIP], "fixer": [FIXED]})
    result = lead.run("task")
    assert result.shipped
    assert result.iterations == 2


def test_restart_on_do_not_ship(home):
    lead, out = make_lead({"coder": [CODE, CODE], "reviewer": [REJECT, SHIP]})
    result = lead.run("task")
    assert result.shipped
    assert result.iterations == 2
    assert any("restarting" in line for line in out)


def test_confirm_declined(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [SHIP]},
                          mode="confirm", confirm=lambda message: False)
    result = lead.run("task")
    assert not result.shipped
    assert result.iterations == 0
    assert "declined" in result.summary


def test_confirm_accepted(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [SHIP]},
                          mode="confirm", confirm=lambda message: True)
    assert lead.run("task").shipped


def test_coder_no_files(home):
    lead, out = make_lead({"coder": [{"files": []}]})
    result = lead.run("task")
    assert not result.shipped
    assert "no files" in result.summary


def test_traversal_skipped(home):
    evil = {"files": [{"path": "../evil.py", "content": "x"}], "smoke_tests": []}
    lead, out = make_lead({"coder": [evil], "reviewer": [SHIP]})
    result = lead.run("task")
    assert not result.shipped
    assert not (workspace.workspace_root() / "evil.py").exists()


def test_history_recorded(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [SHIP]})
    lead.run("write calc")
    entries = history.load()
    assert entries[-1].project == "calc"
    assert entries[-1].status == "ok"
    assert entries[-1].detail == "SHIP"


def test_publisher_called_on_ship(home):
    from core.github.publish import PublishResult

    lead, out = make_lead({"coder": [CODE], "reviewer": [SHIP]})
    calls = []
    lead.publisher = lambda project, task: (calls.append(task)
                                            or PublishResult(True, False, "committed"))
    result = lead.run("write calc")
    assert result.committed
    assert not result.pushed
    assert calls == ["write calc"]
    assert "committed" in "\n".join(out)


def test_publisher_skipped_on_failure(home):
    lead, out = make_lead({"coder": [{"files": []}]})
    calls = []
    lead.publisher = lambda project, task: calls.append(task)
    result = lead.run("task")
    assert not result.committed
    assert calls == []


def test_iteration_cap_from_config(home):
    lead, out = make_lead({"coder": [CODE], "reviewer": [FIX_FIRST], "fixer": [FIXED]})
    lead.cfg.max_iterations = 2
    result = lead.run("task")
    assert not result.shipped
    assert result.iterations == 4


def test_unclear_task_asks_clarification(home):
    notes = "The task is unclear. Please provide more details."
    lead, out = make_lead({"coder": [{"files": [], "notes": notes}]})
    result = lead.run("привет")
    assert result.verdict == "CLARIFY"
    assert not result.shipped
    assert result.summary == notes
    assert result.iterations == 0
    assert any("нужно уточнение" in line for line in out)


def test_no_files_without_notes_still_fails(home):
    lead, out = make_lead({"coder": [{"files": []}]})
    result = lead.run("task")
    assert result.verdict == "DO NOT SHIP"
    assert "no files" in result.summary
