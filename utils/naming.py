"""Project naming from free-form task text (RU/EN)."""

from __future__ import annotations

import re

_TOPICS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"hello.?world|helloworld|привет.?мир", re.I), "hello"),
    (re.compile(r"калькулятор|calculator|\bcalc\b", re.I), "calc"),
    (re.compile(r"\btodo\b|to-?do|задачник|список\s+задач", re.I), "todo"),
    (re.compile(r"чат.?бот|chat\s*bot|telegram", re.I), "chatbot"),
    (re.compile(r"сервер|server|api", re.I), "api"),
    (re.compile(r"игра|game", re.I), "game"),
    (re.compile(r"парсер|parser|scraper", re.I), "parser"),
    (re.compile(r"бот\b|\bbot\b", re.I), "bot"),
]

_LANGS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"javascript|\bjs\b|node\.?js|\bnode\b", re.I), "js"),
    (re.compile(r"typescript|\bts\b", re.I), "ts"),
    (re.compile(r"python|\bpy\b|питон", re.I), "py"),
    (re.compile(r"\brust\b", re.I), "rs"),
    (re.compile(r"\bgo\b|golang", re.I), "go"),
    (re.compile(r"\bjava\b", re.I), "java"),
    (re.compile(r"c\+\+?|\bcpp\b|си\+\+?|с\+\+", re.I), "cpp"),
    (re.compile(r"(?<![a-z])c(?![a-z])|\bси\b", re.I), "c"),
]

_LANG_WORDS = re.compile(
    r"\b(python|javascript|typescript|golang|rust|java|node\.?js|"
    r"питон|си\+\+?|с\+\+|cpp|c\+\+|js|ts|py|go|rs|node)\b",
    re.I,
)

_EXT_LANG = {
    ".py": "py", ".js": "js", ".mjs": "js", ".ts": "ts",
    ".rs": "rs", ".go": "go", ".java": "java",
    ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
}


def slugify(text: str, max_len: int = 40) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return cleaned[:max_len].strip("-") or "project"


def infer_language_tag(task: str) -> str:
    for pattern, tag in _LANGS:
        if pattern.search(task):
            return tag
    return ""


def infer_project_name(task: str, max_len: int = 40) -> str:
    base = "project"
    for pattern, slug in _TOPICS:
        if pattern.search(task):
            base = slug
            break
    else:
        cleaned = _LANG_WORDS.sub(" ", task)
        cleaned = re.sub(
            r"\b(напиши|сделай|создай|выведи|write|make|create|print|show)\b",
            " ",
            cleaned,
            flags=re.I,
        )
        base = slugify(cleaned, max_len=max_len)

    base = slugify(_LANG_WORDS.sub(" ", base.replace("-", " ")), max_len=max_len)

    tag = infer_language_tag(task)
    if tag and base in {"project", tag, "app", ""}:
        base = "app"
    if tag and not (base == tag or base.endswith("-" + tag)):
        base = f"{base}-{tag}"
    return slugify(base, max_len=max_len) or "project"


def files_language_tag(paths: list[str]) -> str:
    counts: dict[str, int] = {}
    for rel in paths:
        dot = rel.rfind(".")
        if dot < 0:
            continue
        tag = _EXT_LANG.get(rel[dot:].lower())
        if tag:
            counts[tag] = counts.get(tag, 0) + 1
    if not counts:
        return ""
    return max(counts, key=counts.get)
