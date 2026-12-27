"""Phase 1: set types, tracking modes, supersets, editable history, repeat/save."""

from datetime import datetime, timedelta

import pytest

from app.services import training
from app.services.training import ConflictError, ValidationError


@pytest.fixture()
def session(app):
    db_session = app.extensions["db"].session
    yield db_session
    db_session.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _start(session, catalogue, *exercise_ids):
    workout = training.start_workout(session, catalogue)
    session.commit()
    for exercise_id in exercise_ids:
        training.add_workout_exercise(session, workout.id, exercise_id, catalogue)
    session.commit()
    return training.get_workout(session, workout.id)


def test_set_type_defaults_and_validation(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    wset = exercise.sets[0]
    assert wset.set_type == "normal"
    updated = training.update_workout_set(session, wset.id, set_type="warmup",
                                          reps=5, completed=True)
    session.commit()
    assert updated.set_type == "warmup"
    with pytest.raises(ValidationError):
        training.update_workout_set(session, wset.id, set_type="bogus")
    added = training.add_workout_set(session, exercise.id, reps=8, set_type="drop")
    assert added.set_type == "drop"


def test_warmup_sets_excluded_from_stats_and_prs(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    ids = [s.id for s in exercise.sets]
    training.update_workout_set(session, ids[0], weight=100, reps=1, completed=True,
                                set_type="warmup")
    training.update_workout_set(session, ids[1], weight=60, reps=8, completed=True)
    session.commit()
    training.finish_workout(session, workout.id)
    session.commit()
    stats = training.workout_stats(training.get_workout(session, workout.id))
    assert stats["sets"] == 1
    assert stats["volume"] == 480
    history = training.exercise_history(session, "push_up")
    assert history["prs"]["heaviest_weight"] == 60
    assert len(history["sessions"][0]["sets"]) == 1


def test_duration_and_distance_tracking(session, catalogue):
    workout = _start(session, catalogue, "plank", "db_farmer_carry")
    plank = workout.exercises[0]
    carry = workout.exercises[1]
    assert plank.tracking == "duration"
    assert carry.tracking == "distance"

    with pytest.raises(ValidationError):
        training.update_workout_set(session, plank.sets[0].id, completed=True)
    duration_set = training.update_workout_set(
        session, plank.sets[0].id, duration_seconds=45, completed=True)
    session.commit()
    assert duration_set.duration_seconds == 45

    with pytest.raises(ValidationError):
        training.update_workout_set(session, carry.sets[0].id, completed=True)
    with pytest.raises(ValidationError):
        training.update_workout_set(session, carry.sets[0].id, distance_m=-3)
    distance_set = training.update_workout_set(
        session, carry.sets[0].id, distance_m=40, weight=20, completed=True)
    session.commit()
    assert distance_set.distance_m == 40

    training.finish_workout(session, workout.id)
    session.commit()
    payload = training.workout_to_dict(training.get_workout(session, workout.id),
                                       catalogue)
    assert payload["exercises"][0]["tracking"] == "duration"
    assert payload["exercises"][0]["sets"][0]["duration_seconds"] == 45
    assert payload["exercises"][1]["sets"][0]["distance_m"] == 40
    history = training.exercise_history(session, "plank")
    assert history["prs"]["best_duration_seconds"] == 45
    carry_history = training.exercise_history(session, "db_farmer_carry")
    assert carry_history["prs"]["best_distance_m"] == 40


def test_plan_tracking_and_set_type_prefill(session, catalogue):
    plan = training.create_plan(session, "Core")
    session.commit()
    exercise = training.add_plan_exercise(
        session, plan.id, "plank", catalogue,
        sets=[{"reps_min": 30, "reps_max": 60, "set_type": "warmup"}])
    session.commit()
    assert exercise.tracking == "duration"
    pset = training.add_plan_set(session, exercise.id, reps_min=30, reps_max=60,
                                 set_type="warmup")
    session.commit()
    assert pset.set_type == "warmup"
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    copied = training.get_workout(session, workout.id).exercises[0]
    assert copied.tracking == "duration"
    assert all(s.set_type == "warmup" for s in copied.sets)


def test_superset_grouping_plans_and_workouts(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    first = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    second = training.add_plan_exercise(session, plan.id, "db_row", catalogue)
    session.commit()
    training.update_plan_exercise(session, first.id, superset_group=1)
    training.update_plan_exercise(session, second.id, superset_group=1)
    session.commit()
    payload = training.plan_to_dict(training.get_plan(session, plan.id), catalogue)
    assert payload["exercises"][0]["superset_group"] == 1
    assert payload["exercises"][0]["superset_label"] == "A1"
    assert payload["exercises"][1]["superset_label"] == "A2"
    with pytest.raises(ValidationError):
        training.update_plan_exercise(session, first.id, superset_group=0)

    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    wpayload = training.workout_to_dict(training.get_workout(session, workout.id),
                                        catalogue)
    assert wpayload["exercises"][0]["superset_group"] == 1
    assert wpayload["exercises"][1]["superset_label"] == "A2"
    # clearing the group
    training.update_workout_exercise(session, wpayload["exercises"][0]["id"],
                                    superset_group=None)
    session.commit()
    assert training.workout_to_dict(
        training.get_workout(session, workout.id), catalogue)["exercises"][0]["superset_group"] is None


def test_duplicate_and_move_workout_sets(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    ids = [s.id for s in exercise.sets]
    training.update_workout_set(session, ids[0], weight=60, reps=8, completed=True)
    duplicate = training.duplicate_workout_set(session, ids[0])
    session.commit()
    assert duplicate.id != ids[0]
    assert duplicate.position == 1
    assert duplicate.weight == 60 and duplicate.reps == 8
    assert duplicate.completed is False
    ordered = sorted(
        training.get_workout(session, workout.id).exercises[0].sets,
        key=lambda s: s.position)
    assert [s.id for s in ordered][:2] == [ids[0], duplicate.id]

    training.move_workout_set(session, duplicate.id, -1)
    session.commit()
    ordered = sorted(
        training.get_workout(session, workout.id).exercises[0].sets,
        key=lambda s: s.position)
    assert ordered[0].id == duplicate.id


def test_replace_workout_exercise(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    training.update_workout_set(session, exercise.sets[0].id, reps=7, completed=True)
    session.commit()
    replaced = training.replace_workout_exercise(session, exercise.id, "incline_push_up",
                                                 catalogue)
    session.commit()
    assert replaced.exercise_id == "incline_push_up"
    assert replaced.tracking == "reps"
    assert len(replaced.sets) == 3
    with pytest.raises(ValidationError):
        training.replace_workout_exercise(session, exercise.id, "nope", catalogue)


def test_repeat_workout_and_active_conflict(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    training.update_workout_set(session, exercise.sets[0].id, weight=60, reps=8,
                                completed=True)
    session.commit()
    training.finish_workout(session, workout.id)
    session.commit()
    repeated = training.repeat_workout(session, catalogue, workout.id)
    session.commit()
    assert repeated.id != workout.id
    assert repeated.finished_at is None
    copied = repeated.exercises[0]
    assert copied.exercise_id == "push_up"
    assert copied.sets[0].weight == 60
    assert copied.sets[0].completed is False
    assert copied.sets[0].reps is None
    with pytest.raises(ConflictError):
        training.repeat_workout(session, catalogue, workout.id)


def test_save_workout_as_plan(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    training.update_workout_set(session, exercise.sets[0].id, weight=50, reps=10,
                                completed=True)
    session.commit()
    training.finish_workout(session, workout.id)
    session.commit()
    plan = training.save_workout_as_plan(session, workout.id, name="Saved Push",
                                         catalogue=catalogue)
    session.commit()
    assert plan.name == "Saved Push"
    assert len(plan.exercises) == 1
    saved = plan.exercises[0]
    assert saved.exercise_id == "push_up"
    assert saved.tracking == "reps"
    assert saved.sets[0].reps_min == 10 and saved.sets[0].weight == 50


def test_editable_finished_workout_recalculates_stats_and_prs(session, catalogue):
    workout = _start(session, catalogue, "push_up")
    exercise = workout.exercises[0]
    ids = [s.id for s in exercise.sets]
    training.update_workout_set(session, ids[0], weight=50, reps=10, completed=True)
    session.commit()
    training.finish_workout(session, workout.id)
    session.commit()
    finished_at = training.get_workout(session, workout.id).finished_at

    # edits are allowed after finishing
    training.update_workout(session, workout.id, name="Edited Push", notes="fixed")
    training.update_workout_set(session, ids[0], weight=55, reps=10, completed=True)
    training.update_workout_set(session, ids[1], weight=60, reps=8, completed=True)
    started = datetime(2026, 12, 1, 10, 0, 0)
    finished = started + timedelta(minutes=45)
    training.update_workout(session, workout.id, started_at=started, finished_at=finished)
    session.commit()

    edited = training.get_workout(session, workout.id)
    assert edited.name == "Edited Push"
    assert edited.finished_at == finished
    stats = training.workout_stats(edited)
    assert stats["volume"] == 55 * 10 + 60 * 8
    assert stats["duration_seconds"] == 45 * 60
    history = training.exercise_history(session, "push_up")
    assert history["prs"]["heaviest_weight"] == 60
    assert history["prs"]["best_1rm"] == round(60 * (1 + 8 / 30), 1)
    # finishing an already finished workout still conflicts
    with pytest.raises(ConflictError):
        training.finish_workout(session, workout.id)
