from core.provider_catalog.discovery import (
    FUZZY_THRESHOLD,
    fuzzy_score,
    providers_for_model,
    search_providers,
    suggest_provider,
)


def test_substring_is_exact_match():
    assert fuzzy_score("mistral", "Mistral AI") == 1.0


def test_empty_query_zero():
    assert fuzzy_score("", "mistral") == 0.0
    assert fuzzy_score("x", "") == 0.0


def test_typo_scores_high():
    assert fuzzy_score("mistrl", "mistral") >= 0.9


def test_search_typo_finds_mistral(catalog):
    matches = search_providers(catalog.providers, "mistrl")
    assert matches
    assert matches[0][1].id == "mistral"
    assert matches[0][0] >= FUZZY_THRESHOLD


def test_search_no_match(catalog):
    assert search_providers(catalog.providers, "zzzzzz") == []


def test_search_limit_and_order(catalog):
    matches = search_providers(catalog.providers, "e", limit=2)
    assert len(matches) <= 2
    scores = [score for score, _ in matches]
    assert scores == sorted(scores, reverse=True)


def test_suggest_returns_best_even_below_threshold(catalog):
    hint = suggest_provider(catalog.providers, "mistrl")
    assert hint is not None
    assert hint.id == "mistral"


def test_providers_for_model_exact(catalog):
    found = providers_for_model(catalog.providers, "deepseek-chat")
    assert [(info.id, model.id) for info, model in found] == [("deepseek", "deepseek-chat")]


def test_providers_for_model_partial(catalog):
    found = providers_for_model(catalog.providers, "mistral-large")
    assert found[0][0].id == "mistral"


def test_providers_for_model_none(catalog):
    assert providers_for_model(catalog.providers, "zzzzzz") == []
