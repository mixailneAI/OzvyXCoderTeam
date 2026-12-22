import sys
from pathlib import Path

import pytest

from core.provider_catalog.catalog import Catalog, parse_catalog

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Isolated HOME: no test touches the real ~/.ozvyx."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    return tmp_path


@pytest.fixture
def catalog_raw():
    return {
        "mistral": {
            "id": "mistral", "name": "Mistral AI", "api": "https://api.mistral.ai/v1",
            "env": ["MISTRAL_API_KEY"],
            "models": {
                "mistral-large-latest": {
                    "id": "mistral-large-latest", "name": "Mistral Large",
                    "reasoning": False, "tool_call": True,
                    "limit": {"context": 128000, "output": 8192},
                    "cost": {"input": 2.0, "output": 6.0},
                },
                "mistral-small-latest": {
                    "id": "mistral-small-latest", "name": "Mistral Small",
                    "limit": {"context": 32000, "output": 4096},
                },
            },
        },
        "deepseek": {
            "id": "deepseek", "name": "DeepSeek", "api": "https://api.deepseek.com/v1",
            "env": ["DEEPSEEK_API_KEY"],
            "models": {"deepseek-chat": {"id": "deepseek-chat", "name": "DeepSeek Chat",
                                         "tool_call": True,
                                         "limit": {"context": 64000, "output": 8192}}},
        },
        "openrouter": {
            "id": "openrouter", "name": "OpenRouter", "api": "https://openrouter.ai/api/v1",
            "models": {"openrouter/auto": {"id": "openrouter/auto", "name": "Auto"}},
        },
        "anthropic": {
            "id": "anthropic", "name": "Anthropic", "api": "https://api.anthropic.com/v1",
            "models": {"claude-sonnet-4-5": {"id": "claude-sonnet-4-5", "name": "Claude Sonnet 4.5",
                                             "reasoning": True,
                                             "limit": {"context": 200000, "output": 64000}}},
        },
        "broken": {
            "id": "broken", "name": "Broken",
            "models": {"m": {"id": "m", "limit": {"context": "abc"}}},
        },
    }


@pytest.fixture
def catalog(catalog_raw):
    return Catalog(parse_catalog(catalog_raw), "cache")
