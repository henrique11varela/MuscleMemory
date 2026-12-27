"""Workout service: sessions, set logging, finishing, history and PRs."""

from datetime import datetime

import pytest

from app.services import training
from app.services.training import ConflictError, NotFoundError, ValidationError


@pytest.fixture()
def session(app):
    db_session = app.extensions["db"].session
    yield db_session
    db_session.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _plan_with_push_up(session, catalogue, name="Push"):
    plan = training.create_plan(session, name)
    session.commit()
    training.add_plan_exercise(session, plan.id, "push_up", catalogue, rest_seconds=120)
    session.commit()
    return plan


def test_start_workout_copies_plan_and_targets(session, catalogue):
    plan = _plan_with_push_up(session, catalogue)
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    assert workout.id
    assert workout.plan_id == plan.id
    assert workout.name == "Push"
    assert workout.started_at is not None
    assert workout.finished_at is None
    assert len(workout.exercises) == 1
    exercise = workout.exercises[0]
    assert exercise.exercise_id == "push_up"
    assert exercise.rest_seconds == 120
    assert len(exercise.sets) == 3
    first = exercise.sets[0]
    assert first.completed is False
    assert first.reps is None
    assert first.weight is None
    assert first.target_reps_min <= first.target_reps_max


def test_start_empty_workout(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    assert workout.name == "Workout"
    assert workout.plan_id is None
    assert workout.exercises == []


def test_start_workout_with_custom_name(session, catalogue):
    workout = training.start_workout(session, catalogue, name="Morning session")
    session.commit()
    assert workout.name == "Morning session"


def test_only_one_active_workout(session, catalogue):
    first = training.start_workout(session, catalogue)
    session.commit()
    with pytest.raises(ConflictError) as exc:
        training.start_workout(session, catalogue)
    assert exc.value.status == 409
    assert training.active_workout(session).id == first.id


def test_workout_exercises_add_remove_reorder(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    first = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    second = training.add_workout_exercise(session, workout.id, "pull_up", catalogue)
    session.commit()
    assert [e.exercise_id for e in training.get_workout(session, workout.id).exercises] == [
        "push_up", "pull_up"]
    assert len(first.sets) == 3

    training.reorder_workout_exercises(session, workout.id, [second.id, first.id])
    session.commit()
    ordered = sorted(training.get_workout(session, workout.id).exercises,
                     key=lambda e: e.position)
    assert [e.id for e in ordered] == [second.id, first.id]

    training.remove_workout_exercise(session, second.id)
    session.commit()
    remaining = training.get_workout(session, workout.id).exercises
    assert [e.exercise_id for e in remaining] == ["push_up"]
    assert remaining[0].position == 0

    with pytest.raises(ValidationError):
        training.add_workout_exercise(session, workout.id, "nope", catalogue)


def test_workout_sets_logging_and_validation(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    exercise = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    session.commit()
    first = exercise.sets[0]

    updated = training.update_workout_set(session, first.id, weight=60, reps=8)
    session.commit()
    assert updated.weight == 60 and updated.reps == 8 and updated.completed is False

    with pytest.raises(ValidationError):
        training.update_workout_set(session, exercise.sets[1].id, completed=True)  # no reps
    with pytest.raises(ValidationError):
        training.update_workout_set(session, first.id, weight=-5)
    with pytest.raises(ValidationError):
        training.update_workout_set(session, first.id, reps=0)
    with pytest.raises(ValidationError):
        training.update_workout_set(session, first.id, rpe=11)

    completed = training.update_workout_set(session, first.id, completed=True, rpe=8)
    session.commit()
    assert completed.completed is True and completed.rpe == 8

    added = training.add_workout_set(session, exercise.id, weight=62.5, reps=6)
    session.commit()
    assert added.position == len(exercise.sets) - 1
    assert added.weight == 62.5 and added.reps == 6

    training.delete_workout_set(session, added.id)
    session.commit()
    remaining = sorted(
        training.get_workout(session, workout.id).exercises[0].sets,
        key=lambda s: s.position)
    assert [s.position for s in remaining] == list(range(len(remaining)))


def test_workout_notes_and_finish(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    exercise = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    session.commit()
    training.update_workout_set(session, exercise.sets[0].id, weight=50, reps=10,
                                completed=True)
    training.update_workout_set(session, exercise.sets[1].id, weight=50, reps=8,
                                completed=True)
    session.commit()

    training.update_workout(session, workout.id, notes="felt strong")
    session.commit()
    finished = training.finish_workout(session, workout.id)
    session.commit()
    assert finished.finished_at is not None
    assert finished.notes == "felt strong"
    stats = training.workout_stats(finished)
    assert stats["sets"] == 2
    assert stats["exercises"] == 1
    assert stats["volume"] == 50 * 10 + 50 * 8
    assert stats["duration_seconds"] is not None and stats["duration_seconds"] >= 0

    with pytest.raises(ConflictError):
        training.finish_workout(session, workout.id)
    # finished workouts stay editable (edit mode recalculates stats/PRs)
    updated = training.update_workout(session, workout.id, name="Changed")
    assert updated.name == "Changed"
    changed_set = training.update_workout_set(session, exercise.sets[0].id, reps=12)
    assert changed_set.reps == 12
    extra_set = training.add_workout_set(session, exercise.id, reps=5)
    assert extra_set.reps == 5


def test_unknown_workout_and_set_raise_not_found(session):
    with pytest.raises(NotFoundError):
        training.get_workout(session, 999)
    with pytest.raises(NotFoundError):
        training.update_workout_set(session, 999, reps=5)


def test_delete_workout(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    training.delete_workout(session, workout.id)
    session.commit()
    with pytest.raises(NotFoundError):
        training.get_workout(session, workout.id)


def test_previous_performance_uses_last_finished_workout(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    exercise = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    session.commit()
    training.update_workout_set(session, exercise.sets[0].id, weight=40, reps=10,
                                completed=True)
    session.commit()
    # active workouts do not count as previous
    assert training.last_performance(session, "push_up") is None

    training.finish_workout(session, workout.id)
    session.commit()
    previous = training.last_performance(session, "push_up")
    assert previous["workout_id"] == workout.id
    assert previous["sets"] == [{"weight": 40.0, "reps": 10, "rpe": None,
                                 "per_side": False, "duration_seconds": None,
                                 "distance_m": None, "set_type": "normal"}]


def test_exercise_history_and_prs(session, catalogue):
    workout = training.start_workout(session, catalogue)
    session.commit()
    exercise = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    session.commit()
    ids = [s.id for s in exercise.sets]
    training.update_workout_set(session, ids[0], weight=60, reps=8, completed=True)
    training.update_workout_set(session, ids[1], weight=65, reps=6, completed=True)
    training.update_workout_set(session, ids[2], weight=100, reps=1, completed=False)
    session.commit()
    # not finished yet -> not in history
    history = training.exercise_history(session, "push_up")
    assert history["sessions"] == []
    assert history["prs"]["heaviest_weight"] is None

    training.finish_workout(session, workout.id)
    session.commit()
    history = training.exercise_history(session, "push_up")
    assert len(history["sessions"]) == 1
    entry = history["sessions"][0]
    assert entry["workout_id"] == workout.id
    assert len(entry["sets"]) == 2
    prs = history["prs"]
    assert prs["heaviest_weight"] == 65.0
    assert prs["best_reps"] == 8
    assert prs["best_1rm"] == round(65 * (1 + 6 / 30), 1)
    assert prs["last_performed"] is not None

    # a second, later workout updates PRs
    second = training.start_workout(session, catalogue)
    session.commit()
    ex2 = training.add_workout_exercise(session, second.id, "push_up", catalogue)
    session.commit()
    training.update_workout_set(session, ex2.sets[0].id, weight=70, reps=5,
                                completed=True)
    training.finish_workout(session, second.id)
    session.commit()
    history = training.exercise_history(session, "push_up")
    assert [e["workout_id"] for e in history["sessions"]] == [second.id, workout.id]
    assert history["prs"]["heaviest_weight"] == 70.0
