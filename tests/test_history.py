from core.history import history


def test_append_load(home):
    history.append("task one", project="calc", detail="mistral")
    history.append("task two", status="error", detail="boom")
    entries = history.load()
    assert [e.task for e in entries] == ["task one", "task two"]
    assert entries[0].project == "calc"
    assert entries[1].status == "error"
    assert entries[0].ts


def test_limit(home):
    for i in range(5):
        history.append(f"t{i}")
    assert [e.task for e in history.load(2)] == ["t3", "t4"]


def test_missing_file(home):
    assert history.load() == []


def test_corrupt_lines_skipped(home):
    history.append("good")
    path = history.history_path()
    with path.open("a", encoding="utf-8") as stream:
        stream.write("{broken\n")
        stream.write("[1,2]\n")
        stream.write('{"no_ts": 1}\n')
    assert [e.task for e in history.load()] == ["good"]
