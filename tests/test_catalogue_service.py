"""Catalogue service: the single implementation shared by the API and the CLI."""

import os

import pytest

from app.services.catalogue import Catalogue

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "data", "exercises.json")


@pytest.fixture(scope="module")
def catalogue():
    return Catalogue.load(PATH)


def test_loads_every_entry(catalogue):
    assert catalogue.count == 204
    assert len(catalogue.by_id) == 204


def test_get_returns_none_for_unknown(catalogue):
    assert catalogue.get("nope") is None


def test_get_returns_the_entry(catalogue):
    entry = catalogue.get("push_up")
    assert entry["name"] == "Push-Up"
    assert entry["primaryMuscles"]


def test_search_ranks_name_matches_first(catalogue):
    results = catalogue.search("pistol")
    assert results[0]["id"] == "pistol_squat"


def test_search_requires_all_terms_by_default(catalogue):
    assert catalogue.search("pistol handstand") == []


def test_search_any_term_mode(catalogue):
    ids = {e["id"] for e in catalogue.search("pistol handstand", any_term=True)}
    assert "pistol_squat" in ids
    assert "wall_handstand_hold" in ids


def test_search_equipment_bodyweight(catalogue):
    results = catalogue.search("", equipment="bodyweight", limit=50)
    assert results and all(entry["equipment"] == [] for entry in results)


def test_search_home_only(catalogue):
    results = catalogue.search("", home_only=True, limit=50)
    assert results and all(entry["homeFriendly"] for entry in results)


def test_search_respects_the_limit(catalogue):
    assert len(catalogue.search("", limit=5)) == 5


def test_facets_are_unique_and_sorted(catalogue):
    assert catalogue.facets()["levels"] == ["advanced", "beginner", "intermediate"]
    assert "chest" in catalogue.facets()["muscles"]
    assert catalogue.facets()["equipment"][0] == "ab_wheel"


def test_related_entries_resolve_ladders(catalogue):
    related = catalogue.related("push_up")
    assert related["regressions"][0]["id"] == "knee_push_up"
    assert related["progressions"][0]["id"] == "decline_push_up"


def test_related_ignores_missing_references(catalogue):
    related = catalogue.related("australian_pull_up")
    assert related["regressions"] == []


def test_stats(catalogue):
    stats = catalogue.stats()
    assert stats["total"] == 204
    assert stats["with_photos"] == 204
    assert stats["bodyweight"] == 66
