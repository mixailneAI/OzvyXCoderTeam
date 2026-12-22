from utils.naming import slugify


def test_slugify_basic():
    assert slugify("Write a Calculator in Python!") == "write-a-calculator-in-python"


def test_slugify_cyrillic_fallback():
    assert slugify("напиши калькулятор") == "project"


def test_slugify_empty():
    assert slugify("") == "project"
    assert slugify("!!!") == "project"


def test_slugify_max_len():
    assert len(slugify("a" * 100)) == 40
