from core import config as cfgmod
from core.config import Config
from core.history import history
from core.workspace import workspace
from ui import project_picker as picker


def test_projects_empty(home):
    out = []
    picker.handle("projects", "", Config(), out.append)
    assert "No projects yet" in "\n".join(out)


def test_open_creates_and_persists(home):
    cfg = Config()
    out = []
    picker.handle("open", "calc", cfg, out.append)
    assert cfg.active_project == "calc"
    assert cfgmod.load_config().active_project == "calc"
    assert workspace.list_projects() == ["calc"]
    assert "created" in "\n".join(out)


def test_open_existing(home):
    workspace.create("calc")
    cfg = Config()
    out = []
    picker.handle("open", "calc", cfg, out.append)
    body = "\n".join(out)
    assert "opened: calc" in body
    assert "created" not in body


def test_open_invalid_name(home):
    out = []
    picker.handle("open", "../evil", Config(), out.append)
    assert "invalid project name" in out[0]


def test_open_usage(home):
    out = []
    picker.handle("open", "", Config(), out.append)
    assert "usage" in out[0]


def test_projects_active_marker(home):
    workspace.create("calc")
    workspace.create("demo")
    out = []
    picker.handle("projects", "", Config(active_project="calc"), out.append)
    body = "\n".join(out)
    assert "calc (active)" in body
    assert "demo" in body


def test_close(home):
    cfg = Config(active_project="calc")
    cfgmod.save_config(cfg)
    out = []
    picker.handle("close", "", cfg, out.append)
    assert cfg.active_project == ""
    assert cfgmod.load_config().active_project == ""


def test_close_no_active(home):
    out = []
    picker.handle("close", "", Config(), out.append)
    assert "no active project" in out[0]


def test_delete_confirmed(home):
    workspace.create("calc")
    cfg = Config(active_project="calc")
    out = []
    picker.handle("delete", "calc", cfg, out.append, confirm=lambda msg: True)
    assert workspace.list_projects() == []
    assert cfg.active_project == ""


def test_delete_declined(home):
    workspace.create("calc")
    out = []
    picker.handle("delete", "calc", Config(), out.append, confirm=lambda msg: False)
    assert workspace.list_projects() == ["calc"]
    assert "kept" in "\n".join(out)


def test_delete_default_denies(home):
    workspace.create("calc")
    out = []
    picker.handle("delete", "calc", Config(), out.append)
    assert workspace.list_projects() == ["calc"]


def test_delete_missing(home):
    out = []
    picker.handle("delete", "nope", Config(), out.append, confirm=lambda msg: True)
    assert "not found" in out[0]


def test_export_default_dest(home):
    project = workspace.create("calc")
    (project / "main.py").write_text("print(1)\n")
    out = []
    picker.handle("export", "calc", Config(), out.append)
    assert (workspace.workspace_root() / "calc.zip").is_file()
    assert "exported" in out[0]


def test_export_custom_dest(home, tmp_path):
    workspace.create("calc")
    dest = tmp_path / "custom.zip"
    out = []
    picker.handle("export", f"calc {dest}", Config(), out.append)
    assert dest.is_file()


def test_export_missing(home):
    out = []
    picker.handle("export", "nope", Config(), out.append)
    assert "not found" in out[0]


def test_history_output(home):
    history.append("do thing", project="calc", detail="mistral")
    out = []
    picker.handle("history", "", Config(), out.append)
    body = "\n".join(out)
    assert "do thing" in body
    assert "(calc)" in body
    assert "mistral" in body


def test_history_empty(home):
    out = []
    picker.handle("history", "", Config(), out.append)
    assert "history is empty" in out[0]


def test_history_limit(home):
    for i in range(12):
        history.append(f"t{i}")
    out = []
    picker.handle("history", "3", Config(), out.append)
    assert len(out) == 3
