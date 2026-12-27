"""JSON API tests — the API must mirror the CLI search exactly."""

def test_search_returns_all_entries_by_default(client):
    payload = client.get("/api/exercises").get_json()
    assert payload["count"] >= 200
    assert len(payload["results"]) == 20  # default limit
    assert set(payload["results"][0]) >= {"id", "name", "pattern", "level", "media"}


def test_search_matches_free_text(client):
    payload = client.get("/api/exercises?q=pistol").get_json()
    assert [entry["id"] for entry in payload["results"]][0] == "pistol_squat"


def test_search_filters_by_muscle(client):
    payload = client.get("/api/exercises?muscle=chest&limit=50").get_json()
    assert payload["count"] > 0
    assert all(
        "chest" in entry["primaryMuscles"] + entry["secondaryMuscles"]
        for entry in payload["results"]
    )


def test_search_filters_by_equipment_bodyweight(client):
    payload = client.get("/api/exercises?equipment=bodyweight&limit=50").get_json()
    assert payload["count"] > 0
    assert all(entry["equipment"] == [] for entry in payload["results"])


def test_search_filters_by_level_and_pattern(client):
    payload = client.get("/api/exercises?level=advanced&pattern=skill").get_json()
    assert payload["count"] > 0
    assert all(entry["level"] == "advanced" for entry in payload["results"])
    assert all(entry["pattern"] == "skill" for entry in payload["results"])


def test_search_limit_is_capped(client):
    payload = client.get("/api/exercises?limit=9999").get_json()
    assert len(payload["results"]) <= 200


def test_single_exercise_payload(client):
    response = client.get("/api/exercises/push_up")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["id"] == "push_up"
    assert payload["media"][0]["url"] == "media/gifs/push_up.gif"
    assert payload["media"][1]["url"].startswith("media/photos/push_up/")
    assert payload["media"][-1]["url"] == "media/diagrams/push_up.svg"
    assert payload["progressions"] == ["decline_push_up"]


def test_unknown_exercise_returns_404_json(client):
    response = client.get("/api/exercises/nope")
    assert response.status_code == 404
    assert response.get_json()["error"] == "not found"


def test_api_and_cli_agree_on_ranking(client):
    import importlib.util
    import json
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cli_path = os.path.join(root, ".ai", "tools", "exercise_search.py")
    spec = importlib.util.spec_from_file_location("exercise_search", cli_path)
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)

    api_ids = [e["id"] for e in client.get("/api/exercises?q=pull-up").get_json()["results"]]
    with open(os.path.join(root, "data", "exercises.json")) as fh:
        cli_ids = [e["id"] for e in cli.search(json.load(fh), "pull-up", limit=20)]
    assert api_ids == cli_ids
