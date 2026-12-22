from ui.verify import commands, is_test


def test_is_test():
    assert is_test("test_main.py")
    assert is_test("tests/main_test.py")
    assert not is_test("main.py")


def test_python_commands(tmp_path):
    lines = commands(tmp_path, ["main.py", "test_main.py"])
    assert lines[0] == f"cd {tmp_path}"
    assert "python3 main.py" in lines
    assert "python3 test_main.py" in lines


def test_javascript_commands(tmp_path):
    lines = commands(tmp_path, ["app.js"])
    assert "node app.js" in lines


def test_compiled_language_cd_only(tmp_path):
    assert commands(tmp_path, ["a.rs"]) == [f"cd {tmp_path}"]


def test_no_files(tmp_path):
    assert commands(tmp_path, []) == [f"cd {tmp_path}"]
