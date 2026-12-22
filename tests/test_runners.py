import sys

import pytest

from core.sandbox.policy import PolicyError
from executors.runners import detect_language, interpreter_for, run_command, run_file


def test_run_success(tmp_path):
    script = tmp_path / "ok.py"
    script.write_text("print('hello')\n", encoding="utf-8")
    result = run_command([sys.executable, str(script)], tmp_path)
    assert result.ok
    assert "hello" in result.stdout


def test_run_failure(tmp_path):
    script = tmp_path / "bad.py"
    script.write_text("raise SystemExit(3)\n", encoding="utf-8")
    result = run_command([sys.executable, str(script)], tmp_path)
    assert not result.ok
    assert result.exit_code == 3


def test_timeout(tmp_path):
    script = tmp_path / "slow.py"
    script.write_text("import time; time.sleep(5)\n", encoding="utf-8")
    result = run_command([sys.executable, str(script)], tmp_path, timeout=0.5)
    assert result.timed_out
    assert not result.ok


def test_missing_executable(tmp_path):
    assert not run_command(["definitely-not-a-real-binary-xyz"], tmp_path).ok


def test_policy_blocks(tmp_path):
    with pytest.raises(PolicyError):
        run_command(["sudo", "ls"], tmp_path)


@pytest.mark.parametrize(("paths", "expected"), [
    (["a.py"], "python"), (["x.js"], "javascript"), (["m.rs"], "rust"), ([], "unknown"),
])
def test_detect_language(paths, expected):
    assert detect_language(paths) == expected


def test_interpreter_python():
    assert interpreter_for("python") == [sys.executable]


def test_interpreter_unsupported():
    assert interpreter_for("rust") is None


def test_run_file_unsupported_language(tmp_path):
    assert run_file(tmp_path / "a.rb", "ruby", tmp_path) is None


def test_run_file_python(tmp_path):
    script = tmp_path / "t.py"
    script.write_text("print(1)\n", encoding="utf-8")
    result = run_file(script, "python", tmp_path)
    assert result is not None
    assert result.ok


def test_compiled_missing_toolchain(tmp_path, monkeypatch):
    from executors import runners

    monkeypatch.setattr(runners, "tool_available", lambda name: False)
    result = runners.run_file(tmp_path / "a.rs", "rust", tmp_path)
    assert result is not None
    assert not result.ok
    assert "toolchain" in result.output


def test_compiled_uses_toolchain(tmp_path, monkeypatch):
    from executors import runners

    calls = []
    monkeypatch.setattr(runners, "tool_available", lambda name: True)
    monkeypatch.setattr(runners.isolation, "prepare",
                        lambda cmd, cwd, mode="restricted": (cmd, {}, None))
    monkeypatch.setattr(runners, "run_command",
                        lambda command, cwd, timeout=60.0, **kwargs:
                        calls.append(command) or runners.RunResult(command, 0, "", ""))
    source = tmp_path / "main.rs"
    source.write_text("fn main() {}\n", encoding="utf-8")
    result = runners.run_file(source, "rust", tmp_path)
    assert result is not None and result.ok
    assert calls[0][0] == "rustc"
    assert calls[1][0].endswith("main")


def test_provision_called_when_missing(tmp_path, monkeypatch):
    from core.deps import Provision
    from executors import runners

    asked = []
    monkeypatch.setattr(runners, "tool_available", lambda name: False)
    result = runners.run_file(tmp_path / "a.go", "go", tmp_path,
                              provision=lambda tool: asked.append(tool) or Provision(tool, False))
    assert asked == ["go"]
    assert result is not None and not result.ok


def test_unknown_language_returns_none(tmp_path):
    from executors import runners

    assert runners.run_file(tmp_path / "a.txt", "unknown", tmp_path) is None


def test_rust_compile_and_run(tmp_path):
    """End-to-end compiled runner; skipped where rustc is absent."""
    import shutil

    import pytest

    import subprocess

    if shutil.which("rustc") is None:
        pytest.skip("rustc not installed")
    probe = subprocess.run(["rustc", "--version"], capture_output=True)
    if probe.returncode != 0:
        pytest.skip("rustc unusable: rustup default toolchain not configured")
    source = tmp_path / "hello.rs"
    source.write_text('fn main() { println!("rust-ok"); }\n', encoding="utf-8")
    result = run_file(source, "rust", tmp_path)
    assert result is not None
    assert result.ok, result.output
    assert "rust-ok" in result.stdout


def test_timeout_kills_group(tmp_path):
    import sys

    script = tmp_path / "spawn.py"
    script.write_text(
        "import subprocess, sys, time\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
        "time.sleep(30)\n",
        encoding="utf-8",
    )
    result = run_command([sys.executable, str(script)], tmp_path, timeout=0.7)
    assert result.timed_out
    assert not result.ok
