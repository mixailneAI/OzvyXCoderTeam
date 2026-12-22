"""Translation lookup: requested language -> English -> the key itself."""

from __future__ import annotations

from core.i18n import en, ru

_LANGS = {"en": en.STRINGS, "ru": ru.STRINGS}
DEFAULT_LANGUAGE = "ru"


def languages() -> list[str]:
    return sorted(_LANGS)


def strings(language: str) -> dict[str, str]:
    return _LANGS.get(language, en.STRINGS)


def t(key: str, language: str = DEFAULT_LANGUAGE, **values: object) -> str:
    """Never raises on a missing key: falls back to English, then to the key."""
    text = strings(language).get(key) or en.STRINGS.get(key) or key
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError):
        return text
