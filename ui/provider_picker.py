"""/providers commands and /ask: list, add, search, model, remove, one-shot chat."""

from __future__ import annotations

import contextlib
from collections.abc import Callable

from core import config as cfgmod
from core.config import Config
from core.history import history
from core.llm_providers import PROVIDERS, LLMError, LLMProvider, OpenAICompatibleProvider
from core.provider_catalog.catalog import Catalog, load_catalog
from core.provider_catalog.models import ProviderInfo
from core.provider_catalog.discovery import (
    providers_for_model,
    search_providers,
    suggest_provider,
)
from core.team.fallback import FallbackManager, build_order
from ui.theme import styled

USAGE = ("usage: /providers [add <id> | search <query> | model <name> | models <id> "
         "| use <id> <model> | remove <id> | test <id>]")


def configured_ids() -> list[str]:
    return sorted(name for name in cfgmod.load_keys() if name != "github")


def _resolve(query: str, catalog: Catalog, echo: Callable[[str], None]) -> str | None:
    """Exact built-in/catalog id, else fuzzy match, else 'did you mean'."""
    if query in PROVIDERS or catalog.get(query):
        return query
    matches = search_providers(catalog.providers, query)
    if matches:
        return matches[0][1].id
    hint = suggest_provider(catalog.providers, query)
    if hint:
        echo(f"Неизвестный провайдер: {query!r}")
        echo(f"Возможно, вы имели в виду: {hint.name} ({hint.id})")
        echo("Пример: /providers add mistral")
    else:
        echo(f"Неизвестный провайдер: {query!r}. Каталог пуст (офлайн?).")
        echo("Пример: /providers add mistral")
    return None


def _list(cfg: Config, echo: Callable[[str], None], catalog: Catalog | None) -> None:
    cat = catalog if catalog is not None else load_catalog()
    ids = configured_ids()
    if not ids:
        echo("No providers configured. /providers add <id>")
    for pid in ids:
        marker = " (active)" if pid == cfg.provider else ""
        if pid in PROVIDERS:
            name = PROVIDERS[pid].name
        else:
            info = cat.get(pid)
            name = info.name if info else pid
        echo(f"  {pid}{marker} — {name}")
    suffix = " (offline, cache empty)" if cat.source == "empty" else ""
    echo(f"Available in catalog: {len(cat)}{suffix}")


def _add(query: str, cfg: Config, echo: Callable[[str], None], catalog: Catalog | None,
         ensure_key: Callable[..., str | None]) -> None:
    cat = catalog if catalog is not None else load_catalog()
    pid = _resolve(query, cat, echo)
    if pid is None:
        return
    info = cat.get(pid)
    if pid in PROVIDERS:
        cls = PROVIDERS[pid]
        label = cls.name
        default_model = choose_model(cls, info)
    else:
        if info is None or not info.api:
            echo(f"{pid}: no OpenAI-compatible API endpoint in catalog; cannot configure yet.")
            return
        label = info.name
        default_model = next(iter(info.models), "")
    key = ensure_key(pid, label)
    if not key:
        echo(f"{pid}: no key — skipped.")
        return
    cfg.provider = pid
    cfg.model = default_model
    cfgmod.save_config(cfg)
    origin = "catalog" if info is not None and info.models else "built-in default"
    echo(styled(f"Provider set: {pid} ({label}), model: {cfg.model} [{origin}]",
                "bold green"))
    echo(f"Models: /providers models {pid} | switch: /providers use {pid} <model>")


def _search(query: str, echo: Callable[[str], None], catalog: Catalog | None) -> None:
    cat = catalog if catalog is not None else load_catalog()
    matches = search_providers(cat.providers, query)
    if not matches:
        hint = suggest_provider(cat.providers, query)
        if hint:
            echo(f"Возможно, вы имели в виду: {hint.name}")
        else:
            echo("No matches (catalog empty/offline?).")
        return
    if matches[0][1].id != query.lower():
        echo(f"Возможно, вы имели в виду: {matches[0][1].name}")
    for score, info in matches:
        echo(f"  {info.id} — {info.name} ({len(info.models)} models, match {score:.2f})")


def _model(query: str, echo: Callable[[str], None], catalog: Catalog | None) -> None:
    cat = catalog if catalog is not None else load_catalog()
    found = providers_for_model(cat.providers, query)
    if not found:
        echo(f"No providers offer a model matching '{query}'.")
        return
    for info, model in found[:20]:
        echo(f"  {info.id}: {model.id} (ctx {model.context})")


def _remove(pid: str, cfg: Config, echo: Callable[[str], None]) -> None:
    if not cfgmod.remove_key(pid):
        echo(f"{pid}: no stored key.")
        return
    if cfg.provider == pid:
        cfg.provider = ""
        cfg.model = ""
        cfgmod.save_config(cfg)
    echo(f"{pid}: key removed.")


def handle(arg: str, cfg: Config, echo: Callable[[str], None], *,
           catalog: Catalog | None = None,
           ensure_key: Callable[..., str | None] | None = None) -> None:
    ensure_key = ensure_key or cfgmod.ensure_key
    parts = arg.split()
    sub = parts[0] if parts else ""
    rest = " ".join(parts[1:])
    if not sub:
        _list(cfg, echo, catalog)
    elif sub == "add" and rest:
        _add(rest, cfg, echo, catalog, ensure_key)
    elif sub == "search" and rest:
        _search(rest, echo, catalog)
    elif sub == "model" and rest:
        _model(rest, echo, catalog)
    elif sub == "remove" and rest:
        _remove(rest, cfg, echo)
    elif sub == "models" and rest:
        _models(rest, echo, catalog)
    elif sub == "use" and rest:
        pair = rest.split()
        if len(pair) < 2:
            echo("usage: /providers use <id> <model>")
        else:
            _use(pair[0], pair[1], cfg, echo)
    elif sub == "test":
        pid = rest.strip() or cfg.provider
        if not pid:
            echo("usage: /providers test [<id>]  (or set active provider first)")
        else:
            _test(pid, cfg, echo, catalog)
    else:
        echo(USAGE)


def _record(prompt: str, cfg: Config, status: str, detail: str) -> None:
    with contextlib.suppress(OSError):
        history.append(prompt, project=cfg.active_project, status=status, detail=detail)


def ask(prompt: str, cfg: Config, echo: Callable[[str], None], *,
        catalog: Catalog | None = None,
        ask_confirm: Callable[[str], bool] | None = None) -> None:
    """One-shot LLM request through the fallback chain; recorded in task history."""
    configured = configured_ids()
    if not configured:
        echo("No providers configured. /providers add <id>")
        return
    order = build_order(cfg.provider, cfg.fallback_order, configured)
    if catalog is not None:
        cat = catalog
    elif any(pid not in PROVIDERS for pid in order):
        cat = load_catalog()
    else:
        cat = Catalog({}, "empty")

    manager = FallbackManager(order, build_factory(cfg, cat), ask=ask_confirm)
    try:
        pid, text = manager.call([{"role": "user", "content": prompt}])
    except LLMError as exc:
        _record(prompt, cfg, "error", str(exc))
        echo(str(exc))
        return
    _record(prompt, cfg, "ok", pid)
    echo(f"[{pid}] {text}")


def build_factory(cfg: Config, cat: Catalog) -> Callable[[str], LLMProvider | None]:
    """Provider factory shared by /ask and the agent team."""

    def factory(pid: str) -> LLMProvider | None:
        key = cfgmod.get_key(pid)
        if not key:
            return None
        model = cfg.model if pid == cfg.provider else None
        if pid in PROVIDERS:
            return PROVIDERS[pid](key, model=model)
        info = cat.get(pid)
        if info and info.api and info.models:
            return OpenAICompatibleProvider.for_catalog(
                pid, info.name, info.api, key, model or next(iter(info.models)))
        return None

    return factory


def _test(pid: str, cfg: Config, echo: Callable[[str], None],
          catalog: Catalog | None) -> None:
    """Preflight: real request with the stored key, tiny output budget."""
    cat = catalog if catalog is not None else load_catalog()
    provider = build_factory(cfg, cat)(pid)
    if provider is None:
        echo(f"{pid}: no key or no driver. /providers add {pid}")
        return
    try:
        text = provider.chat([{"role": "user", "content": "ping"}], max_tokens=5)
    except LLMError as exc:
        echo(styled(f"{pid}: FAIL — {exc}", "bold red"))
        return
    echo(styled(f"{pid}: OK — {text.strip()[:80]}", "bold green"))


def choose_model(cls: type[LLMProvider], info: ProviderInfo | None) -> str:
    """Prefer the provider's ranked models that the catalog actually lists."""
    candidates = list(cls.preferred_models) or [cls.default_model]
    if info is not None and info.models:
        for name in candidates:
            if name in info.models:
                return name
        return next(iter(info.models))
    return cls.default_model


def _models(pid: str, echo: Callable[[str], None], catalog: Catalog | None) -> None:
    cat = catalog if catalog is not None else load_catalog()
    info = cat.get(pid)
    if info is None or not info.models:
        fallback = PROVIDERS[pid].default_model if pid in PROVIDERS else "unknown"
        echo(f"{pid}: catalog empty/offline. Built-in default: {fallback}")
        return
    for model in info.models.values():
        echo(f"  {model.id} (ctx {model.context}, tools={model.tool_call})")


def _use(pid: str, model: str, cfg: Config, echo: Callable[[str], None]) -> None:
    cfg.provider = pid
    cfg.model = model
    cfgmod.save_config(cfg)
    echo(styled(f"Provider set: {pid}, model: {model}", "bold green"))
