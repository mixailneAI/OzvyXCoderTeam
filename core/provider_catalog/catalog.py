"""models.dev catalog: fetch, 24h cache, stale-on-error degradation."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from pathlib import Path

import requests

from core.platform import get_config_dir
from core.provider_catalog.models import ProviderInfo
from utils.helpers import atomic_write_text

log = logging.getLogger(__name__)

CATALOG_URL = "https://models.dev/api.json"
CACHE_TTL_SECONDS = 24 * 3600


def cache_path() -> Path:
    return get_config_dir() / "catalog.json"


def parse_catalog(raw: dict) -> dict[str, ProviderInfo]:
    providers: dict[str, ProviderInfo] = {}
    for key, value in raw.items():
        if not isinstance(value, dict):
            continue
        try:
            info = ProviderInfo.from_raw({"id": key, **value})
        except (ValueError, TypeError) as exc:
            log.warning("catalog: skipping provider %s (%s)", key, exc)
            continue
        providers[info.id] = info
    return providers


class Catalog:
    """providers dict + source flag: cache | network | stale-cache | empty."""

    def __init__(self, providers: dict[str, ProviderInfo], source: str) -> None:
        self.providers = providers
        self.source = source

    def get(self, provider_id: str) -> ProviderInfo | None:
        return self.providers.get(provider_id)

    def __len__(self) -> int:
        return len(self.providers)


def _fetch_json(url: str) -> dict:
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def load_catalog(*, path: Path | None = None, force: bool = False,
                 fetcher: Callable[[str], dict] | None = None) -> Catalog:
    """Fresh cache -> cache; else network; on failure -> stale cache; else empty."""
    path = path or cache_path()
    fetcher = fetcher or _fetch_json
    cached_raw: dict | None = None
    fresh = False
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            cached_raw = raw
            fresh = (time.time() - path.stat().st_mtime) < CACHE_TTL_SECONDS
    except (OSError, ValueError):
        cached_raw = None
    if cached_raw is not None and fresh and not force:
        return Catalog(parse_catalog(cached_raw), "cache")
    try:
        raw = fetcher(CATALOG_URL)
        if not isinstance(raw, dict):
            raise ValueError("catalog payload is not an object")
    except Exception as exc:
        log.warning("catalog fetch failed (%s)", exc)
        if cached_raw is not None:
            return Catalog(parse_catalog(cached_raw), "stale-cache")
        return Catalog({}, "empty")
    atomic_write_text(path, json.dumps(raw, ensure_ascii=False))
    return Catalog(parse_catalog(raw), "network")
