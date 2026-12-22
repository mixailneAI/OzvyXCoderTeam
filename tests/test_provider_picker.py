from core import config as cfgmod
from core.config import Config
from core.history import history
from core.llm_providers import PROVIDERS, LLMError
from core.llm_providers.base import LLMProvider
from ui import provider_picker as picker


class FakeProvider(LLMProvider):
    id = "fake"
    default_model = "fake-model"

    def __init__(self, api_key, model=None, timeout=60.0):
        super().__init__(api_key, model=model, timeout=timeout)

    def chat(self, messages, **options):
        return "hello"


class FailingProvider(FakeProvider):
    def chat(self, messages, **options):
        raise LLMError("401 unauthorized", status=401, kind="permanent")


def fake_ensure_key(pid, label):
    cfgmod.set_key(pid, "k" * 32)
    return "k" * 32


def test_list_configured_and_active(home, catalog):
    cfgmod.set_key("mistral", "k" * 32)
    cfgmod.set_key("github", "ghp_" + "x" * 36)
    cfg = Config(provider="mistral")
    out = []
    picker.handle("", cfg, out.append, catalog=catalog)
    body = "\n".join(out)
    assert "mistral (active)" in body
    assert "github" not in body
    assert "Available in catalog: 4" in body


def test_add_builtin(home, catalog):
    cfg = Config()
    out = []
    picker.handle("add mistral", cfg, out.append, catalog=catalog, ensure_key=fake_ensure_key)
    assert cfg.provider == "mistral"
    assert cfg.model == "mistral-small-latest"
    assert cfgmod.get_key("mistral") == "k" * 32
    assert cfgmod.load_config().provider == "mistral"


def test_add_typo_resolves(home, catalog):
    cfg = Config()
    out = []
    picker.handle("add mistrl", cfg, out.append, catalog=catalog, ensure_key=fake_ensure_key)
    assert cfg.provider == "mistral"


def test_add_unknown_suggests(home, catalog):
    cfg = Config()
    out = []
    picker.handle("add zzzz", cfg, out.append, catalog=catalog, ensure_key=fake_ensure_key)
    assert cfg.provider == ""
    assert "Возможно, вы имели в виду" in "\n".join(out)


def test_add_catalog_generic(home, catalog):
    cfg = Config()
    out = []
    picker.handle("add anthropic", cfg, out.append, catalog=catalog, ensure_key=fake_ensure_key)
    assert cfg.provider == "anthropic"
    assert cfg.model == "claude-sonnet-4-5"


def test_add_declined_key(home, catalog):
    cfg = Config()
    out = []
    picker.handle("add mistral", cfg, out.append, catalog=catalog,
                  ensure_key=lambda pid, label: None)
    assert cfg.provider == ""
    assert "skipped" in "\n".join(out)


def test_search_typo_phrase(home, catalog):
    out = []
    picker.handle("search mistrl", Config(), out.append, catalog=catalog)
    body = "\n".join(out)
    assert "Возможно, вы имели в виду: Mistral AI" in body
    assert "mistral" in body


def test_model_lookup(home, catalog):
    out = []
    picker.handle("model deepseek-chat", Config(), out.append, catalog=catalog)
    assert "deepseek: deepseek-chat" in "\n".join(out)


def test_remove_clears_active(home, catalog):
    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral", model="mistral-large-latest")
    cfgmod.save_config(cfg)
    out = []
    picker.handle("remove mistral", cfg, out.append, catalog=catalog)
    assert cfgmod.get_key("mistral") is None
    assert cfg.provider == ""
    assert cfgmod.load_config().provider == ""


def test_remove_missing(home, catalog):
    out = []
    picker.handle("remove mistral", Config(), out.append, catalog=catalog)
    assert "no stored key" in out[0]


def test_usage_on_bad_subcommand(home, catalog):
    out = []
    picker.handle("frobnicate", Config(), out.append, catalog=catalog)
    assert "usage" in out[0]


def test_ask_without_providers(home):
    out = []
    picker.ask("hi", Config(), out.append)
    assert "No providers configured" in out[0]


def test_ask_success(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FakeProvider)
    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral", model="fake-model")
    out = []
    picker.ask("hi", cfg, out.append, catalog=catalog)
    assert out == ["[mistral] hello"]


def test_ask_falls_back(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FailingProvider)
    monkeypatch.setitem(PROVIDERS, "deepseek", FakeProvider)
    cfgmod.set_key("mistral", "k" * 32)
    cfgmod.set_key("deepseek", "k" * 32)
    cfg = Config(provider="mistral", fallback_order=["deepseek"])
    out = []
    picker.ask("hi", cfg, out.append, catalog=catalog)
    assert out == ["[deepseek] hello"]


def test_ask_all_fail(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FailingProvider)
    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral")
    out = []
    picker.ask("hi", cfg, out.append, catalog=catalog)
    assert "all providers failed" in out[0]


def test_ask_records_history(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FakeProvider)
    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral", model="fake-model", active_project="calc")
    out = []
    picker.ask("hi", cfg, out.append, catalog=catalog)
    entries = history.load()
    assert len(entries) == 1
    assert entries[0].task == "hi"
    assert entries[0].status == "ok"
    assert entries[0].project == "calc"
    assert entries[0].detail == "mistral"


def test_ask_error_records_history(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FailingProvider)
    cfgmod.set_key("mistral", "k" * 32)
    cfg = Config(provider="mistral")
    out = []
    picker.ask("hi", cfg, out.append, catalog=catalog)
    entries = history.load()
    assert entries[0].status == "error"
    assert "all providers failed" in entries[0].detail


def test_provider_test_command(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FakeProvider)
    cfgmod.set_key("mistral", "k" * 32)
    out = []
    picker.handle("test mistral", Config(provider="mistral"), out.append, catalog=catalog)
    assert "mistral: OK" in out[0]


def test_provider_test_without_key(home, catalog):
    out = []
    picker.handle("test mistral", Config(), out.append, catalog=catalog)
    assert "no key" in out[0]


def test_provider_test_failure(home, catalog, monkeypatch):
    monkeypatch.setitem(PROVIDERS, "mistral", FailingProvider)
    cfgmod.set_key("mistral", "k" * 32)
    out = []
    picker.handle("test mistral", Config(provider="mistral"), out.append, catalog=catalog)
    assert "FAIL" in out[0]


def test_models_lists_catalog(home, catalog):
    out = []
    picker.handle("models mistral", Config(), out.append, catalog=catalog)
    body = "\n".join(out)
    assert "mistral-large-latest" in body
    assert "mistral-small-latest" in body


def test_use_sets_model(home, catalog):
    cfg = Config()
    out = []
    picker.handle("use mistral codestral-latest", cfg, out.append, catalog=catalog)
    assert cfg.provider == "mistral"
    assert cfg.model == "codestral-latest"
    assert cfgmod.load_config().model == "codestral-latest"


def test_use_usage(home, catalog):
    out = []
    picker.handle("use mistral", Config(), out.append, catalog=catalog)
    assert "usage" in out[0]


def test_choose_model_prefers_ranked_catalog_entry():
    from core.llm_providers import MistralProvider
    from core.provider_catalog.models import ModelInfo, ProviderInfo

    info = ProviderInfo(id="mistral", name="Mistral AI", models={
        "codestral-latest": ModelInfo(id="codestral-latest", name="Codestral"),
        "mistral-small-latest": ModelInfo(id="mistral-small-latest", name="Small"),
    })
    assert picker.choose_model(MistralProvider, info) == "codestral-latest"


def test_choose_model_without_catalog():
    from core.llm_providers import MistralProvider

    assert picker.choose_model(MistralProvider, None) == "codestral-latest"
