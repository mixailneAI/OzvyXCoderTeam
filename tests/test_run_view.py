from core.config import Config
from ui.run_view import smalltalk_reply


def test_greeting_russian():
    reply = smalltalk_reply("привет", Config(active_project="calc"))
    assert reply is not None
    assert "калькулятор" in reply
    assert "calc" in reply


def test_greeting_english_and_punctuation():
    assert smalltalk_reply("Hello!", Config()) is not None
    assert smalltalk_reply("  hi.  ", Config()) is not None


def test_real_task_is_not_greeting():
    assert smalltalk_reply("напиши калькулятор на python", Config()) is None
    assert smalltalk_reply("привет, напиши парсер", Config()) is None


def test_greeting_without_project():
    reply = smalltalk_reply("привет", Config())
    assert reply is not None
    assert "в проекте" not in reply
