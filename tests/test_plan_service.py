"""Plan service: CRUD, ordering, catalogue validation and target sets."""

import pytest

from app.services import training
from app.services.training import (
    ConflictError,
    NotFoundError,
    ValidationError,
)


@pytest.fixture()
def session(app):
    db_session = app.extensions["db"].session
    yield db_session
    db_session.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def test_create_and_get_plan(session):
    plan = training.create_plan(session, "Push Day", notes="Chest and triceps")
    session.commit()
    assert plan.id
    fetched = training.get_plan(session, plan.id)
    assert fetched.name == "Push Day"
    assert fetched.notes == "Chest and triceps"


def test_blank_plan_name_is_rejected(session):
    with pytest.raises(ValidationError):
        training.create_plan(session, "   ")
    with pytest.raises(ValidationError):
        training.create_plan(session, "x" * 81)


def test_unknown_plan_raises_not_found(session):
    with pytest.raises(NotFoundError):
        training.get_plan(session, 999)


def test_update_plan_rename_and_notes(session):
    plan = training.create_plan(session, "Push")
    session.commit()
    updated = training.update_plan(session, plan.id, name="Pull", notes="Back")
    session.commit()
    assert updated.name == "Pull" and updated.notes == "Back"
    with pytest.raises(ValidationError):
        training.update_plan(session, plan.id, name="")


def test_list_plans_is_sorted_by_name(session):
    for name in ("Legs", "Arms", "Push"):
        training.create_plan(session, name)
    session.commit()
    assert [p.name for p in training.list_plans(session)] == ["Arms", "Legs", "Push"]


def test_delete_plan_removes_it(session):
    plan = training.create_plan(session, "Temp")
    session.commit()
    plan_id = plan.id
    training.delete_plan(session, plan_id)
    session.commit()
    with pytest.raises(NotFoundError):
        training.get_plan(session, plan_id)


def test_delete_plan_keeps_finished_workouts(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    session.commit()
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    training.finish_workout(session, workout.id)
    session.commit()
    training.delete_plan(session, plan.id)
    session.commit()
    kept = training.get_workout(session, workout.id)
    assert kept.plan_id is None
    assert kept.finished_at is not None


def test_duplicate_plan_copies_exercises_and_sets(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    session.commit()
    copy = training.duplicate_plan(session, plan.id)
    session.commit()
    assert copy.id != plan.id
    assert copy.name == "Push copy"
    assert len(copy.exercises) == 1
    assert copy.exercises[0].exercise_id == "push_up"
    assert len(copy.exercises[0].sets) == 3


def test_add_exercise_uses_catalogue_prescription(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    exercise = training.add_plan_exercise(
        session, plan.id, "push_up", catalogue, rest_seconds=120)
    session.commit()
    assert exercise.exercise_id == "push_up"
    assert exercise.rest_seconds == 120
    assert len(exercise.sets) == 3
    assert exercise.sets[0].reps_min <= exercise.sets[0].reps_max
    assert exercise.sets[0].weight is None


def test_add_exercise_per_side_from_catalogue(session, catalogue):
    plan = training.create_plan(session, "Accessories")
    session.commit()
    exercise = training.add_plan_exercise(session, plan.id, "band_clamshell", catalogue)
    session.commit()
    assert all(pset.per_side for pset in exercise.sets)


def test_add_exercise_rejects_unknown_id(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    with pytest.raises(ValidationError):
        training.add_plan_exercise(session, plan.id, "nope", catalogue)


def test_add_exercise_validates_rest_seconds(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    with pytest.raises(ValidationError):
        training.add_plan_exercise(session, plan.id, "push_up", catalogue, rest_seconds=-5)


def test_custom_sets_are_validated(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    exercise = training.add_plan_exercise(
        session, plan.id, "push_up", catalogue,
        sets=[{"reps_min": 5, "reps_max": 5, "weight": 20, "per_side": False}])
    session.commit()
    assert len(exercise.sets) == 1
    assert exercise.sets[0].weight == 20
    with pytest.raises(ValidationError):
        training.add_plan_exercise(
            session, plan.id, "pull_up", catalogue,
            sets=[{"reps_min": 10, "reps_max": 5}])
    with pytest.raises(ValidationError):
        training.add_plan_exercise(
            session, plan.id, "pull_up", catalogue,
            sets=[{"reps_min": 5, "reps_max": 5, "weight": -1}])


def test_remove_exercise_renormalises_positions(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    first = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    second = training.add_plan_exercise(session, plan.id, "pull_up", catalogue)
    third = training.add_plan_exercise(session, plan.id, "plank", catalogue)
    session.commit()
    training.remove_plan_exercise(session, first.id)
    session.commit()
    remaining = sorted(training.get_plan(session, plan.id).exercises,
                       key=lambda e: e.position)
    assert [e.id for e in remaining] == [second.id, third.id]
    assert [e.position for e in remaining] == [0, 1]


def test_reorder_exercises_validates_ids(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    first = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    second = training.add_plan_exercise(session, plan.id, "pull_up", catalogue)
    session.commit()
    training.reorder_plan_exercises(session, plan.id, [second.id, first.id])
    session.commit()
    positions = {e.id: e.position for e in training.get_plan(session, plan.id).exercises}
    assert positions == {first.id: 1, second.id: 0}
    with pytest.raises(ValidationError):
        training.reorder_plan_exercises(session, plan.id, [first.id])


def test_plan_set_crud_and_validation(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    exercise = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    session.commit()
    added = training.add_plan_set(session, exercise.id, reps_min=5, reps_max=5,
                                  weight=40, per_side=False)
    session.commit()
    assert added.position == 3
    updated = training.update_plan_set(session, added.id, weight=45, reps_max=8)
    session.commit()
    assert updated.weight == 45 and updated.reps_max == 8
    with pytest.raises(ValidationError):
        training.update_plan_set(session, added.id, weight=-10)
    with pytest.raises(ValidationError):
        training.update_plan_set(session, added.id, reps_min=10, reps_max=5)
    training.delete_plan_set(session, added.id)
    session.commit()
    exercise = training.get_plan(session, plan.id).exercises[0]
    assert len(exercise.sets) == 3


def test_move_plan_exercise(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    first = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    second = training.add_plan_exercise(session, plan.id, "pull_up", catalogue)
    session.commit()
    training.move_plan_exercise(session, second.id, -1)
    session.commit()
    positions = {e.id: e.position for e in training.get_plan(session, plan.id).exercises}
    assert positions == {second.id: 0, first.id: 1}


def test_active_workout_conflict(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    training.start_workout(session, catalogue, plan_id=plan.id)
    session.commit()
    with pytest.raises(ConflictError):
        training.start_workout(session, catalogue, plan_id=plan.id)
