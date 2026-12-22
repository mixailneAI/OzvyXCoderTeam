"""Fuzzy search over the catalog (SequenceMatcher, threshold 0.6)."""

from __future__ import annotations

from difflib import SequenceMatcher

from core.provider_catalog.models import ModelInfo, ProviderInfo

FUZZY_THRESHOLD = 0.6


def fuzzy_score(query: str, text: str) -> float:
    query, text = query.lower().strip(), text.lower().strip()
    if not query or not text:
        return 0.0
    if query in text:
        return 1.0
    return SequenceMatcher(None, query, text).ratio()


def search_providers(providers: dict[str, ProviderInfo], query: str,
                     limit: int = 5) -> list[tuple[float, ProviderInfo]]:
    scored = []
    for info in providers.values():
        score = max(fuzzy_score(query, info.id), fuzzy_score(query, info.name))
        if score >= FUZZY_THRESHOLD:
            scored.append((score, info))
    scored.sort(key=lambda pair: (-pair[0], pair[1].id))
    return scored[:limit]


def suggest_provider(providers: dict[str, ProviderInfo], query: str) -> ProviderInfo | None:
    """Best candidate even below threshold — for 'did you mean' hints."""
    best: tuple[float, ProviderInfo] | None = None
    for info in providers.values():
        score = max(fuzzy_score(query, info.id), fuzzy_score(query, info.name))
        if best is None or score > best[0]:
            best = (score, info)
    return best[1] if best else None


def providers_for_model(providers: dict[str, ProviderInfo],
                        model_query: str) -> list[tuple[ProviderInfo, ModelInfo]]:
    found = []
    for info in providers.values():
        for model in info.models.values():
            score = max(fuzzy_score(model_query, model.id), fuzzy_score(model_query, model.name))
            if score >= FUZZY_THRESHOLD:
                found.append((info, model))
    found.sort(key=lambda pair: (pair[0].id, pair[1].id))
    return found
