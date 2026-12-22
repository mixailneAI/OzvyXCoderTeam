from core.i18n import en, ru
from core.i18n.translator import DEFAULT_LANGUAGE, languages, strings, t


def test_languages():
    assert languages() == ["en", "ru"]


def test_key_parity():
    assert set(en.STRINGS) == set(ru.STRINGS)


def test_russian_lookup():
    assert t("ready", "ru") == ru.STRINGS["ready"]


def test_english_lookup():
    assert t("ready", "en") == en.STRINGS["ready"]


def test_unknown_language_falls_back_to_english():
    assert t("ready", "klingon") == en.STRINGS["ready"]


def test_missing_key_returns_key():
    assert t("no_such_key", "ru") == "no_such_key"


def test_formatting():
    assert "calc" in t("skill_added", "ru", name="calc")


def test_bad_placeholder_does_not_raise():
    assert t("skill_added", "ru") == ru.STRINGS["skill_added"]


def test_default_language_is_russian():
    assert DEFAULT_LANGUAGE == "ru"
    assert strings("ru") is ru.STRINGS
