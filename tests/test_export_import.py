"""JSON backup round-trip and workouts CSV export."""

import csv
import io
import json

import pytest

from app.services import (export, library, measurements, settings as settings_service,
                          training)
from app.services.training import ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _seed(session, catalogue):
    plan = training.create_plan(session, "Push", notes="Chest")
    session.commit()
    training.add_plan_exercise(session, plan.id, "push_up", catalogue, rest_seconds=120)
    session.commit()
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    exercise = workout.exercises[0]
    training.update_workout_set(session, exercise.sets[0].id, weight=60, reps=8,
                                completed=True, rpe=8, set_type="normal")
    training.update_workout_set(session, exercise.sets[1].id, reps=5, completed=True,
                                set_type="warmup")
    training.finish_workout(session, workout.id)
    session.commit()
    measurements.create_measurement(session, "2026-12-01", weight_kg=80, waist=82)
    library.create_custom_exercise(session, "Landmine Press", primary_muscles=["chest"],
                                   tracking="reps", instructions=["Press it."])
    library.set_favorite(session, "push_up", True)
    settings_service.update_settings(session, weekly_goal=5)
    session.commit()


def test_export_contains_all_entities(session, catalogue):
    _seed(session, catalogue)
    payload = export.export_data(session)
    assert payload["version"] == 1
    assert payload["settings"]["units"] == "kg"
    assert payload["plans"][0]["name"] == "Push"
    assert payload["plans"][0]["exercises"][0]["exercise_id"] == "push_up"
    assert payload["workouts"][0]["name"] == "Push"
    assert payload["workouts"][0]["plan_index"] == 0
    assert len(payload["workouts"][0]["exercises"][0]["sets"]) == 3
    assert payload["measurements"][0]["weight_kg"] == 80
    assert payload["custom_exercises"][0]["name"] == "Landmine Press"
    assert payload["favorites"] == ["push_up"]


def test_import_merge_and_replace_roundtrip(session, catalogue):
    _seed(session, catalogue)
    payload = json.loads(json.dumps(export.export_data(session)))

    # merge into a fresh database copy (same session after clearing all)
    export._clear_all(session)
    session.commit()
    result = export.import_data(session, payload, mode="merge", catalogue=catalogue)
    session.commit()
    assert result["plans"] == 1
    assert result["workouts"] == 1
    assert result["measurements"] == 1
    assert result["custom_exercises"] == 1
    plan = training.list_plans(session)[0]
    assert plan.name == "Push"
    assert plan.exercises[0].rest_seconds == 120
    workout = training.list_workouts(session)[0]
    assert workout.plan_id == plan.id
    assert workout.finished_at is not None
    sets = training._sorted_sets(workout.exercises[0])
    assert sets[0].weight == 60 and sets[0].reps == 8 and sets[0].rpe == 8
    assert sets[1].set_type == "warmup"
    assert settings_service.get_settings(session)["units"] == "kg"
    assert library.list_favorites(session) == ["push_up"]
    assert library.list_custom_exercises(session)[0].name == "Landmine Press"
    measurements_rows = measurements.list_measurements(session)
    assert len(measurements_rows) == 1 and measurements_rows[0].weight_kg == 80

    # merge again appends another copy
    export.import_data(session, payload, mode="merge", catalogue=catalogue)
    session.commit()
    assert len(training.list_plans(session)) == 2
    # replace clears and imports once
    export.import_data(session, payload, mode="replace", catalogue=catalogue)
    session.commit()
    assert len(training.list_plans(session)) == 1
    assert len(training.list_workouts(session)) == 1


def test_import_validation(session):
    with pytest.raises(ValidationError):
        export.import_data(session, ["not", "an", "object"])
    with pytest.raises(ValidationError):
        export.import_data(session, {"plans": "nope"})
    with pytest.raises(ValidationError):
        export.import_data(session, {"plans": [{"name": ""}]})
    with pytest.raises(ValidationError):
        export.import_data(session, {"plans": []}, mode="bogus")
    with pytest.raises(ValidationError):
        export.import_data(session, {"settings": "nope"})


def test_backup_download_is_named_after_the_app(client):
    response = client.get("/settings/export")
    assert response.status_code == 200
    assert "muscle-memory-backup.json" in response.headers["Content-Disposition"]


def test_workouts_csv_export(session, catalogue):
    _seed(session, catalogue)
    text = export.export_workouts_csv(session, catalogue)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert len(rows) == 3
    assert rows[0]["workout_name"] == "Push"
    assert rows[0]["exercise_id"] == "push_up"
    assert rows[0]["exercise_name"] == "Push-Up"
    assert rows[0]["weight_kg"] == "60.0"
    assert rows[0]["completed"] == "1"
    assert rows[1]["set_type"] == "warmup"
