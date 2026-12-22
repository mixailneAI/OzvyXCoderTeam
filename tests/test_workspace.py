import pytest

from core.workspace import workspace


@pytest.mark.parametrize("name", [
    "", ".", "..", "a/b", "a\\b", "x<y", 'q"r', " lead", "trail ", "end.",
    "x\x00y", "n" * 101,
])
def test_validate_name_rejects(home, name):
    with pytest.raises(ValueError):
        workspace.validate_name(name)


@pytest.mark.parametrize("name", ["calc", "my-app", "проект1", "a b", "x.y"])
def test_validate_name_accepts(home, name):
    workspace.validate_name(name)


def test_create_list_delete(home):
    assert workspace.list_projects() == []
    path = workspace.create("calc")
    assert path.is_dir()
    workspace.create("demo")
    assert workspace.list_projects() == ["calc", "demo"]
    workspace.delete("calc")
    assert workspace.list_projects() == ["demo"]


def test_delete_missing(home):
    with pytest.raises(FileNotFoundError):
        workspace.delete("nope")


def test_project_dir_traversal(home):
    with pytest.raises(ValueError):
        workspace.project_dir("../evil")
