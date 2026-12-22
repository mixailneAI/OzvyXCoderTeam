import json
import os
import stat

import pytest

from core import config as cfg


def test_defaults_when_missing(home):
    loaded = cfg.load_config()
    assert loaded.mode == "confirm"
    assert loaded.fallback_order == []
    assert loaded.active_project == ""


def test_roundtrip(home):
    original = cfg.Config(mode="auto", provider="mistral", model="mistral-large-latest",
                          fallback_order=["openrouter", "deepseek"], active_project="calc")
    cfg.save_config(original)
    assert cfg.load_config() == original


def test_corrupt_json_falls_back(home):
    cfg.config_path().parent.mkdir(parents=True)
    cfg.config_path().write_text("{not json", encoding="utf-8")
    assert cfg.load_config().mode == "confirm"


def test_non_object_falls_back(home):
    cfg.config_path().parent.mkdir(parents=True)
    cfg.config_path().write_text("[1, 2]", encoding="utf-8")
    assert cfg.load_config().mode == "confirm"


def test_unknown_keys_ignored(home):
    cfg.config_path().parent.mkdir(parents=True)
    cfg.config_path().write_text(json.dumps({"mode": "auto", "bogus": 1}), encoding="utf-8")
    assert cfg.load_config().mode == "auto"


def test_invalid_value_falls_back(home):
    cfg.config_path().parent.mkdir(parents=True)
    cfg.config_path().write_text(json.dumps({"mode": "yolo"}), encoding="utf-8")
    assert cfg.load_config().mode == "confirm"


def test_invalid_active_project_falls_back(home):
    cfg.config_path().parent.mkdir(parents=True)
    cfg.config_path().write_text(json.dumps({"active_project": 42}), encoding="utf-8")
    assert cfg.load_config().active_project == ""


def test_save_validates(home):
    with pytest.raises(ValueError):
        cfg.save_config(cfg.Config(mode="yolo"))
    with pytest.raises(ValueError):
        cfg.save_config(cfg.Config(fallback_order="mistral"))


def test_keys_roundtrip(home):
    cfg.set_key("github", "ghp_" + "x" * 36)
    cfg.set_key("mistral", "m" * 32)
    assert cfg.get_key("github") == "ghp_" + "x" * 36
    assert cfg.get_key("mistral") == "m" * 32
    assert cfg.get_key("absent") is None


@pytest.mark.skipif(os.name != "posix", reason="POSIX permissions")
def test_key_file_permissions(home):
    cfg.set_key("github", "ghp_" + "x" * 36)
    assert stat.S_IMODE(cfg.keys_path().stat().st_mode) == 0o600


def test_remove_key(home):
    cfg.set_key("mistral", "m" * 32)
    cfg.set_key("github", "ghp_" + "x" * 36)
    assert cfg.remove_key("mistral") is True
    assert cfg.get_key("mistral") is None
    assert cfg.get_key("github") == "ghp_" + "x" * 36
    assert cfg.remove_key("mistral") is False


@pytest.mark.parametrize(("name", "value"), [
    ("", "v"), ("a=b", "v"), ("a\nb", "v"), ("ok", ""), ("ok", "a\nb"),
])
def test_set_key_rejects_bad(home, name, value):
    with pytest.raises(ValueError):
        cfg.set_key(name, value)


@pytest.mark.parametrize(("name", "value", "valid"), [
    ("github", "ghp_" + "x" * 36, True),
    ("github", "github_pat_" + "x" * 40, True),
    ("github", "nope", False),
    ("mistral", "short", False),
    ("mistral", "m" * 32, True),
    ("mistral", "has space123", False),
])
def test_validate_key(name, value, valid):
    assert (cfg.validate_key(name, value) is None) == valid


def test_ensure_key_existing_never_prompts(home, monkeypatch):
    cfg.set_key("github", "ghp_" + "x" * 36)

    def boom(_):
        raise AssertionError("must not prompt")

    monkeypatch.setattr(cfg.getpass, "getpass", boom)
    assert cfg.ensure_key("github", "GitHub", interactive=True) == "ghp_" + "x" * 36


def test_ensure_key_prompts_and_stores(home, monkeypatch):
    token = "ghp_" + "y" * 36
    monkeypatch.setattr(cfg.getpass, "getpass", lambda _: token)
    assert cfg.ensure_key("github", "GitHub", interactive=True) == token
    assert cfg.get_key("github") == token


def test_ensure_key_retries_on_invalid(home, monkeypatch):
    token = "ghp_" + "z" * 36
    inputs = iter(["bad-token", token])
    monkeypatch.setattr(cfg.getpass, "getpass", lambda _: next(inputs))
    assert cfg.ensure_key("github", "GitHub", interactive=True) == token


def test_ensure_key_skip_on_empty(home, monkeypatch):
    monkeypatch.setattr(cfg.getpass, "getpass", lambda _: "")
    assert cfg.ensure_key("github", "GitHub", interactive=True) is None
    assert cfg.get_key("github") is None


def test_ensure_key_eof(home, monkeypatch):
    def eof(_):
        raise EOFError

    monkeypatch.setattr(cfg.getpass, "getpass", eof)
    assert cfg.ensure_key("github", "GitHub", interactive=True) is None


def test_ensure_key_non_interactive(home):
    assert cfg.ensure_key("github", "GitHub", interactive=False) is None


def test_git_identity_roundtrip(home):
    cfg.save_config(cfg.Config(git_name="Alice", git_email="alice@example.com"))
    loaded = cfg.load_config()
    assert loaded.git_name == "Alice"
    assert loaded.git_email == "alice@example.com"


def test_auto_push_roundtrip(home):
    assert cfg.load_config().auto_push is False
    cfg.save_config(cfg.Config(auto_push=True))
    assert cfg.load_config().auto_push is True


def test_max_iterations_roundtrip(home):
    assert cfg.load_config().max_iterations == 5
    cfg.save_config(cfg.Config(max_iterations=2))
    assert cfg.load_config().max_iterations == 2
    with pytest.raises(ValueError):
        cfg.save_config(cfg.Config(max_iterations=0))
    with pytest.raises(ValueError):
        cfg.save_config(cfg.Config(max_iterations=99))
