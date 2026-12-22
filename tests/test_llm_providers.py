import pytest

from core.llm_providers import (
    PROVIDERS,
    DeepSeekProvider,
    MistralProvider,
    OpenRouterProvider,
    QwenProvider,
    classify_status,
    make_provider,
)


@pytest.mark.parametrize(("status", "kind"), [
    (401, "permanent"), (402, "permanent"), (403, "permanent"), (404, "permanent"),
    (400, "permanent"), (429, "temporary"), (500, "temporary"), (503, "temporary"),
])
def test_classify_status(status, kind):
    assert classify_status(status) == kind


def test_registry_ids():
    assert set(PROVIDERS) == {"mistral", "qwen", "deepseek", "openrouter"}


@pytest.mark.parametrize(("pid", "cls", "model"), [
    ("mistral", MistralProvider, "codestral-latest"),
    ("qwen", QwenProvider, "qwen-plus"),
    ("deepseek", DeepSeekProvider, "deepseek-chat"),
    ("openrouter", OpenRouterProvider, "openrouter/auto"),
])
def test_make_provider_defaults(pid, cls, model):
    provider = make_provider(pid, "k" * 32)
    assert isinstance(provider, cls)
    assert provider.model == model
    assert provider.base_url.startswith("https://")


def test_make_provider_model_override():
    assert make_provider("mistral", "k" * 32, model="mistral-small-latest").model == \
        "mistral-small-latest"


def test_make_provider_unknown():
    with pytest.raises(KeyError):
        make_provider("nope", "k" * 32)


def test_empty_key_rejected():
    with pytest.raises(ValueError):
        make_provider("mistral", "")
