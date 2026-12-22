import json

import pytest

from core.skills import loader, modes
from core.skills.base import Skill


def test_builtin_names():
    names = set(loader.builtin_skills())
    assert {"research", "reason", "analyze", "mcp", "agent_switch", "github_ops"} <= names


def test_every_builtin_valid():
    for skill in loader.builtin_skills().values():
        skill.validate()
        assert skill.description
        assert skill.system_prompt.strip()


def test_reason_flag():
    assert loader.builtin_skills()["reason"].extra_flags["show_reasoning"] is True


def test_mcp_is_declared_unimplemented():
    skill = loader.builtin_skills()["mcp"]
    assert skill.extra_flags["mcp"] is False
    assert "v2.0" in skill.system_prompt


def test_validate_rejects_empty_prompt():
    with pytest.raises(ValueError):
        Skill(name="x", description="d", system_prompt="  ").validate()


def test_validate_rejects_bad_flags():
    with pytest.raises(ValueError):
        Skill(name="x", description="d", system_prompt="p",
              extra_flags={"a": "yes"}).validate()


def test_from_dict_uses_filename_stem():
    skill = Skill.from_dict({"system_prompt": "p"}, name="custom")
    assert skill.name == "custom"


def test_apply_appends_prompts():
    skills = [loader.builtin_skills()["reason"]]
    out = modes.apply("BASE", skills)
    assert out.startswith("BASE")
    assert "Skill: reason" in out


def test_apply_empty_keeps_prompt():
    assert modes.apply("BASE", []) == "BASE"


def test_flags_later_wins():
    a = Skill(name="a", description="", system_prompt="p", extra_flags={"x": False})
    b = Skill(name="b", description="", system_prompt="p", extra_flags={"x": True})
    assert modes.flags([a, b]) == {"x": True}


def test_tools_deduplicated():
    a = Skill(name="a", description="", system_prompt="p", tools=["t1", "t2"])
    b = Skill(name="b", description="", system_prompt="p", tools=["t2", "t3"])
    assert modes.tools([a, b]) == ["t1", "t2", "t3"]


def test_user_skill_loaded(home):
    directory = loader.user_skills_dir()
    directory.mkdir(parents=True)
    (directory / "mine.json").write_text(
        json.dumps({"description": "d", "system_prompt": "custom prompt"}), encoding="utf-8")
    assert "mine" in loader.user_skills()
    assert "mine" in loader.load_skills()


def test_user_skill_overrides_builtin(home):
    directory = loader.user_skills_dir()
    directory.mkdir(parents=True)
    (directory / "reason.json").write_text(
        json.dumps({"name": "reason", "system_prompt": "overridden"}), encoding="utf-8")
    assert loader.load_skills()["reason"].system_prompt == "overridden"


def test_broken_user_skill_skipped(home):
    directory = loader.user_skills_dir()
    directory.mkdir(parents=True)
    (directory / "bad.json").write_text("{not json", encoding="utf-8")
    (directory / "empty.json").write_text('{"name": "empty"}', encoding="utf-8")
    assert loader.user_skills() == {}


def test_no_user_dir(home):
    assert loader.user_skills() == {}
