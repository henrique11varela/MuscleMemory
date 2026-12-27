"""Custom exercises, favorites and merged library search."""

import pytest

from app.services import library, training
from app.services.training import NotFoundError, ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def test_create_update_archive_custom_exercise(session):
    row = library.create_custom_exercise(
        session, "Landmine Press", pattern="vertical_push",
        primary_muscles=["chest", "anterior_deltoid"], equipment=["barbell"],
        tracking="weight_reps", level="intermediate", mechanics="compound",
        instructions=["Press the bar up and forward.", "Keep the ribs down."],
        notes="Gym only")
    session.commit()
    assert row.slug == "landmine_press"
    entry = library.custom_to_entry(row)
    assert entry["id"] == "custom_landmine_press"
    assert entry["name"] == "Landmine Press"
    assert entry["tracking"] == "weight_reps"
    assert entry["custom"] is True
    assert entry["cues"] == ["Press the bar up and forward.", "Keep the ribs down."]

    updated = library.update_custom_exercise(
        session, row.id, name="Landmine Press", tracking="reps",
        notes="Updated")
    session.commit()
    assert updated.tracking == "reps" and updated.notes == "Updated"

    library.set_custom_archived(session, row.id, True)
    session.commit()
    assert library.list_custom_exercises(session) == []
    assert len(library.list_custom_exercises(session, include_archived=True)) == 1
    assert library.get_custom_by_public_id(session, "custom_landmine_press").archived


def test_custom_exercise_validation_and_unique_slug(session):
    with pytest.raises(ValidationError):
        library.create_custom_exercise(session, "")
    with pytest.raises(ValidationError):
        library.create_custom_exercise(session, "X", pattern="yoga",
                                       primary_muscles=["chest"])
    with pytest.raises(ValidationError):
        library.create_custom_exercise(session, "X", primary_muscles=[])
    with pytest.raises(ValidationError):
        library.create_custom_exercise(session, "X", primary_muscles=["chest"],
                                       equipment=["spaceship"])
    with pytest.raises(ValidationError):
        library.create_custom_exercise(session, "X", primary_muscles=["chest"],
                                       tracking="teleport")
    first = library.create_custom_exercise(session, "Sled Push", primary_muscles=["quads"])
    second = library.create_custom_exercise(session, "Sled Push", primary_muscles=["quads"])
    session.commit()
    assert first.slug == "sled_push"
    assert second.slug == "sled_push_2"
    assert library.custom_to_entry(second)["id"] == "custom_sled_push_2"


def test_library_search_and_get_merges_custom(session, catalogue):
    existing = library.search_library(session, catalogue, "pistol")
    assert existing[0]["id"] == "pistol_squat"

    library.create_custom_exercise(
        session, "Pistol Box Squat", pattern="squat",
        primary_muscles=["quads", "glute_max"], equipment=["chair"],
        tracking="weight_reps", instructions=["Sit to the box and stand."])
    session.commit()
    results = library.search_library(session, catalogue, "pistol box")
    ids = [entry["id"] for entry in results]
    assert "custom_pistol_box_squat" in ids
    found = library.get_library_exercise(session, catalogue, "custom_pistol_box_squat")
    assert found["name"] == "Pistol Box Squat"
    assert library.get_library_exercise(session, catalogue, "nope") is None
    related = library.related_library_entries(session, catalogue, "custom_pistol_box_squat")
    assert related == {"regressions": [], "progressions": []}


def test_favorites_toggle_and_filter(session, catalogue):
    assert library.toggle_favorite(session, "push_up") is True
    session.commit()
    assert library.is_favorite(session, "push_up")
    assert library.list_favorites(session) == ["push_up"]
    filtered = library.search_library(session, catalogue, "", favorites_only=True)
    assert [entry["id"] for entry in filtered] == ["push_up"]
    assert library.toggle_favorite(session, "push_up") is False
    session.commit()
    assert not library.is_favorite(session, "push_up")
    library.set_favorite(session, "push_up", True)
    session.commit()
    assert library.is_favorite(session, "push_up")


def test_custom_exercise_can_be_used_in_plan_and_workout(session, catalogue):
    row = library.create_custom_exercise(
        session, "Cable Row Custom", pattern="horizontal_pull",
        primary_muscles=["lats"], equipment=["resistance_band"],
        tracking="reps", instructions=["Pull to the ribs."])
    session.commit()
    entry = library.custom_to_entry(row)
    plan = training.create_plan(session, "Custom Plan")
    session.commit()

    class Wrap:
        def get(self, key):
            return entry if key == entry["id"] else catalogue.get(key)

    wrapped = Wrap()
    exercise = training.add_plan_exercise(session, plan.id, entry["id"], wrapped)
    session.commit()
    assert exercise.tracking == "reps"
    workout = training.start_workout(session, wrapped, plan_id=plan.id)
    session.commit()
    copied = training.get_workout(session, workout.id).exercises[0]
    assert copied.exercise_id == entry["id"]
    assert copied.tracking == "reps"
