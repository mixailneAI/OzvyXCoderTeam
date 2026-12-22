import pytest

from core.sandbox.policy import PolicyError, check_command, check_path
from utils.helpers import repo_root


def test_empty_command():
    with pytest.raises(PolicyError):
        check_command([])


@pytest.mark.parametrize("command", [
    ["sudo", "ls"], ["dd", "if=/dev/zero"], ["rm", "-rf", "/"],
])
def test_forbidden_commands(command):
    with pytest.raises(PolicyError):
        check_command(command)


def test_allowed_interpreter(tmp_path):
    check_command(["python3", str(tmp_path / "t.py")])


def test_protected_config(home):
    with pytest.raises(PolicyError):
        check_path(home / ".ozvyx" / "key.txt")


def test_protected_app_source():
    with pytest.raises(PolicyError):
        check_path(repo_root() / "core" / "config.py")


def test_skills_readable():
    check_path(repo_root() / "skills" / "research.py")


def test_workspace_readable(home):
    check_path(home / "ozvyx-workspace" / "calc" / "main.py")


@pytest.mark.parametrize("rel", [".git-credentials", ".netrc", ".config/gh/hosts.yml"])
def test_protected_credential_files(home, rel):
    with pytest.raises(PolicyError):
        check_path(home / rel)
