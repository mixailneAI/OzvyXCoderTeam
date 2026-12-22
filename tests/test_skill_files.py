import importlib
import pkgutil
from pathlib import Path

import pytest

import skills
from core.skills.loader import builtin_skills
from skills._build import MIN_LINES, MIN_WORDS, meaningful_words

SPEC_SKILLS = ("research", "reason", "analyze", "mcp", "agent_switch", "github_ops")


def one_skill_modules():
    found = []
    for info in pkgutil.iter_modules(skills.__path__):
        if info.name.startswith("_") or info.name in SPEC_SKILLS:
            continue
        module = importlib.import_module(f"skills.{info.name}")
        skill = getattr(module, "SKILL", None)
        if skill is not None:
            found.append((info.name, skill))
    return found


def test_one_skill_per_file():
    entries = one_skill_modules()
    assert len(entries) == 100
    for module_name, skill in entries:
        assert skill.name.replace("-", "_") == module_name


def test_no_grouped_catalogs_left():
    for info in pkgutil.iter_modules(skills.__path__):
        module = importlib.import_module(f"skills.{info.name}")
        assert getattr(module, "SKILLS", None) is None, info.name


def test_names_unique():
    names = [skill.name for _, skill in one_skill_modules()]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("entry", one_skill_modules(), ids=lambda e: e[0])
def test_line_depth(entry):
    assert len(entry[1].system_prompt.splitlines()) >= MIN_LINES


@pytest.mark.parametrize("entry", one_skill_modules(), ids=lambda e: e[0])
def test_word_depth(entry):
    assert len(meaningful_words(entry[1].system_prompt)) >= MIN_WORDS


def test_loader_sees_every_file():
    found = builtin_skills()
    for _, skill in one_skill_modules():
        assert skill.name in found


def test_spec_skills_present():
    found = builtin_skills()
    for name in SPEC_SKILLS:
        assert name in found


def test_known_tools_only():
    known = {"web_search", "fetch_url", "read_docs",
             "github_create_repo", "github_commit", "github_push", "github_pr"}
    for _, skill in one_skill_modules():
        assert set(skill.tools) <= known, skill.name


def test_old_catalog_files_gone():
    root = Path(skills.__file__).parent
    for name in ("catalog.py", "catalog_quality.py", "craft_python.py", "_incoming.py"):
        assert not (root / name).exists(), name

def test_platform_ops_skills_removed():
    """Скиллы для агентов пользователя, а не для эксплуатации платформы."""
    from pathlib import Path

    import skills

    root = Path(skills.__file__).parent
    for stem in ("container_images", "ci_pipelines", "deployment_strategies",
                 "infrastructure_as_code", "secrets_in_ci",
                 "build_reproducibility", "linux_packaging"):
        assert not (root / f"{stem}.py").exists(), stem


def test_skill_lengths_vary():
    depths = {len(skill.system_prompt.splitlines()) for _, skill in one_skill_modules()}
    assert len(depths) > 1
