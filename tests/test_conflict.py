from core.github import conflict, repo_ops
from core.llm_providers.base import LLMProvider
from executors.runners import RunResult

MARKED = "<<<<<<< HEAD\nx\n=======\ny\n>>>>>>> other\n"


class FakeProvider(LLMProvider):
    id = "fake"

    def __init__(self, reply):
        super().__init__("k" * 32)
        self.reply = reply

    def chat(self, messages, **options):
        return self.reply


def ok_result():
    return RunResult([], 0, "", "")


def wire(monkeypatch, files, added, aborted):
    monkeypatch.setattr(repo_ops, "conflicted_files", lambda path: list(files))
    monkeypatch.setattr(repo_ops, "add",
                        lambda path, paths=None: added.append(paths) or ok_result())
    monkeypatch.setattr(repo_ops, "rebase_continue", lambda path: ok_result())
    monkeypatch.setattr(repo_ops, "rebase_abort",
                        lambda path: aborted.append(1) or ok_result())


def test_no_conflicts(tmp_path):
    result = conflict.resolve(tmp_path, FakeProvider("{}"))
    assert result.ok
    assert result.detail == "no conflicts"


def test_resolve_writes_and_continues(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text(MARKED, encoding="utf-8")
    added, aborted = [], []
    wire(monkeypatch, ["a.py"], added, aborted)
    provider = FakeProvider('{"files": [{"path": "a.py", "content": "merged\\n"}]}')
    result = conflict.resolve(tmp_path, provider)
    assert result.ok, result.detail
    assert (tmp_path / "a.py").read_text(encoding="utf-8") == "merged\n"
    assert added == [["a.py"]]
    assert aborted == []


def test_markers_left_aborts(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text(MARKED, encoding="utf-8")
    added, aborted = [], []
    wire(monkeypatch, ["a.py"], added, aborted)
    provider = FakeProvider('{"files": [{"path": "a.py", "content": "<<<<<<< still"}]}')
    result = conflict.resolve(tmp_path, provider)
    assert not result.ok
    assert aborted == [1]


def test_missing_file_aborts(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text(MARKED, encoding="utf-8")
    added, aborted = [], []
    wire(monkeypatch, ["a.py"], added, aborted)
    result = conflict.resolve(tmp_path, FakeProvider('{"files": []}'))
    assert not result.ok
    assert aborted == [1]


def test_foreign_path_ignored(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text(MARKED, encoding="utf-8")
    added, aborted = [], []
    wire(monkeypatch, ["a.py"], added, aborted)
    provider = FakeProvider('{"files": [{"path": "../evil.py", "content": "x"}]}')
    result = conflict.resolve(tmp_path, provider)
    assert not result.ok
    assert not (tmp_path.parent / "evil.py").exists()
