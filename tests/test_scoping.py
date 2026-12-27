"""Per-user scoping: two family accounts never see each other's data."""

import pytest

from app.services import (
    accounts,
    export,
    library,
    measurements,
    progress,
    programs,
    scope,
    settings as settings_service,
    training,
)
from app.services.scope import ScopeError
from app.services.training import NotFoundError, ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def ana(app, session):
    user = accounts.create_user(session, "ana", "anapassword1")
    session.commit()
    return user.id


def switch(app, session, user_id):
    session.remove()
    scope.bind_user(session, user_id)
    return session


def as_tester(app, session):
    return switch(app, session, app.config["TEST_USER_ID"])


def as_ana(app, session, ana):
    return switch(app, session, ana)


# --------------------------------------------------------------------------- #
# plans / workouts / programs / measurements


def test_plans_are_scoped_to_the_owner(app, session, ana):
    plan = training.create_plan(session, "Tester plan")
    plan_id = plan.id
    session.commit()

    as_ana(app, session, ana)
    assert training.list_plans(session) == []
    with pytest.raises(NotFoundError):
        training.get_plan(session, plan_id)
    with pytest.raises(NotFoundError):
        training.update_plan(session, plan_id, name="Stolen")
    with pytest.raises(NotFoundError):
        training.delete_plan(session, plan_id)


def test_child_rows_are_scoped_through_their_parent(app, session, ana):
    catalogue = app.extensions["catalogue"]
    plan = training.create_plan(session, "Tester plan")
    exercise = training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    workout_exercise = workout.exercises[0]
    workout_set = workout_exercise.sets[0]
    ids = {
        "plan_exercise": exercise.id,
        "set": exercise.sets[0].id,
        "workout": workout.id,
        "workout_exercise": workout_exercise.id,
        "workout_set": workout_set.id,
    }
    session.commit()

    as_ana(app, session, ana)
    with pytest.raises(NotFoundError):
        training.update_plan_exercise(session, ids["plan_exercise"], notes="x")
    with pytest.raises(NotFoundError):
        training.update_plan_set(session, ids["set"], reps_min=3)
    with pytest.raises(NotFoundError):
        training.get_workout(session, ids["workout"])
    with pytest.raises(NotFoundError):
        training.update_workout_exercise(session, ids["workout_exercise"], notes="x")
    with pytest.raises(NotFoundError):
        training.update_workout_set(session, ids["workout_set"], reps=5)
    assert training.active_workout(session) is None
    from app.models import PlanExercise, WorkoutSet

    assert session.get(PlanExercise, ids["plan_exercise"]) is None
    assert session.get(WorkoutSet, ids["workout_set"]) is None


def test_active_workout_is_per_user(app, session, ana):
    catalogue = app.extensions["catalogue"]
    tester_workout = training.start_workout(session, catalogue)
    session.commit()
    as_ana(app, session, ana)
    ana_workout = training.start_workout(session, catalogue)
    assert ana_workout.id != tester_workout.id
    assert training.active_workout(session).id == ana_workout.id
    as_tester(app, session)
    assert training.active_workout(session).id == tester_workout.id


def test_start_workout_from_foreign_plan_is_rejected(app, session, ana):
    catalogue = app.extensions["catalogue"]
    plan = training.create_plan(session, "Tester plan")
    training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    session.commit()
    as_ana(app, session, ana)
    with pytest.raises(NotFoundError):
        training.start_workout(session, catalogue, plan_id=plan.id)


def test_measurements_are_scoped(app, session, ana):
    row = measurements.create_measurement(session, "2026-01-01", weight_kg=80)
    session.commit()
    as_ana(app, session, ana)
    assert measurements.list_measurements(session) == []
    with pytest.raises(NotFoundError):
        measurements.update_measurement(session, row.id, weight_kg=70)
    with pytest.raises(NotFoundError):
        measurements.delete_measurement(session, row.id)
    assert measurements.latest(session) is None


def test_programs_are_scoped_and_foreign_plans_rejected(app, session, ana):
    plan = training.create_plan(session, "Tester plan")
    program = programs.create_program(session, "Tester program")
    session.commit()
    as_ana(app, session, ana)
    assert programs.list_programs(session) == []
    with pytest.raises(NotFoundError):
        programs.get_program(session, program.id)
    ana_program = programs.create_program(session, "Ana program")
    with pytest.raises(ValidationError):
        programs.set_program_day(session, ana_program.id, 0, 0, plan_id=plan.id)


def test_settings_are_independent_per_user(app, session, ana):
    settings_service.update_settings(session, weekly_goal=6, theme="dark")
    session.commit()
    as_ana(app, session, ana)
    defaults = settings_service.get_settings(session)
    assert defaults["weekly_goal"] == 4
    assert defaults["theme"] == "system"
    settings_service.update_settings(session, weekly_goal=2)
    session.commit()
    assert settings_service.get_settings(session)["weekly_goal"] == 2
    as_tester(app, session)
    assert settings_service.get_settings(session)["weekly_goal"] == 6
    assert settings_service.get_settings(session)["theme"] == "dark"


# --------------------------------------------------------------------------- #
# library: custom exercises and favorites


def test_favorites_are_scoped(app, session, ana):
    library.toggle_favorite(session, "push_up")
    session.commit()
    as_ana(app, session, ana)
    assert library.list_favorites(session) == []
    assert library.is_favorite(session, "push_up") is False
    library.toggle_favorite(session, "push_up")
    session.commit()
    assert library.list_favorites(session) == ["push_up"]
    as_tester(app, session)
    assert library.list_favorites(session) == ["push_up"]
    library.toggle_favorite(session, "push_up")
    session.commit()
    assert library.list_favorites(session) == []
    as_ana(app, session, ana)
    assert library.list_favorites(session) == ["push_up"]


def test_custom_exercises_allow_the_same_slug_per_user(app, session, ana):
    tester_row = library.create_custom_exercise(
        session, "Sled Push", primary_muscles=["quads"])
    session.commit()
    as_ana(app, session, ana)
    assert library.list_custom_exercises(session) == []
    assert library.get_custom_by_public_id(session, "custom_sled_push") is None
    ana_row = library.create_custom_exercise(
        session, "Sled Push", primary_muscles=["chest"])
    session.commit()
    assert ana_row.slug == "sled_push"
    assert ana_row.id != tester_row.id
    entry = library.get_custom_by_public_id(session, "custom_sled_push")
    assert entry.id == ana_row.id
    as_tester(app, session)
    assert library.get_custom_by_public_id(session, "custom_sled_push").id == tester_row.id


def test_custom_exercise_crud_is_scoped(app, session, ana):
    row = library.create_custom_exercise(session, "Sled Push", primary_muscles=["quads"])
    session.commit()
    as_ana(app, session, ana)
    with pytest.raises(NotFoundError):
        library.get_custom_exercise(session, row.id)
    with pytest.raises(NotFoundError):
        library.update_custom_exercise(session, row.id, name="Stolen")
    with pytest.raises(NotFoundError):
        library.set_custom_archived(session, row.id, True)


# --------------------------------------------------------------------------- #
# aggregates and export


def test_progress_and_history_only_count_own_workouts(app, session, ana):
    catalogue = app.extensions["catalogue"]
    workout = training.start_workout(session, catalogue, name="Tester session")
    exercise = training.add_workout_exercise(session, workout.id, "push_up", catalogue)
    training.add_workout_set(session, exercise.id, weight=20, reps=10, completed=True)
    training.finish_workout(session, workout.id)
    session.commit()

    as_ana(app, session, ana)
    assert progress.overview(session)["workouts"] == 0
    assert progress.personal_records(session) == []
    assert training.exercise_history(session, "push_up")["sessions"] == []
    assert training.finished_workouts(session) == []
    assert training.last_performance(session, "push_up") is None


def test_export_contains_only_own_data(app, session, ana):
    catalogue = app.extensions["catalogue"]
    training.create_plan(session, "Tester plan")
    workout = training.start_workout(session, catalogue, name="Tester session")
    training.finish_workout(session, workout.id)
    measurements.create_measurement(session, "2026-01-01", weight_kg=80)
    library.create_custom_exercise(session, "Sled Push", primary_muscles=["quads"])
    library.toggle_favorite(session, "push_up")
    settings_service.update_settings(session, weekly_goal=6)
    session.commit()

    as_ana(app, session, ana)
    payload = export.export_data(session)
    assert payload["plans"] == []
    assert payload["workouts"] == []
    assert payload["measurements"] == []
    assert payload["custom_exercises"] == []
    assert payload["favorites"] == []
    assert payload["programs"] == []
    assert payload["settings"]["weekly_goal"] == 4


def test_import_replace_clears_only_own_rows(app, session, ana):
    catalogue = app.extensions["catalogue"]
    training.create_plan(session, "Tester plan")
    session.commit()
    as_ana(app, session, ana)
    training.create_plan(session, "Ana plan")
    session.commit()
    export.import_data(session, {"plans": [{"name": "Fresh plan"}]}, mode="replace")
    session.commit()
    assert [p.name for p in training.list_plans(session)] == ["Fresh plan"]
    as_tester(app, session)
    assert [p.name for p in training.list_plans(session)] == ["Tester plan"]


# --------------------------------------------------------------------------- #
# default-deny


def test_unbound_session_cannot_touch_owned_data(app, session):
    session.remove()
    scope.clear_user(session)
    with pytest.raises(ScopeError):
        training.list_plans(session)
    with pytest.raises(ScopeError):
        settings_service.get_settings(session)
    session.expunge_all()
    with pytest.raises(ScopeError):
        training.create_plan(session, "Nope")
    with pytest.raises(ScopeError):
        library.toggle_favorite(session, "push_up")


def test_unbound_session_can_still_read_users(app, session):
    session.remove()
    scope.clear_user(session)
    assert accounts.count_users(session) >= 1


def test_new_rows_are_stamped_with_the_bound_user(app, session):
    plan = training.create_plan(session, "Stamped")
    assert plan.user_id == app.config["TEST_USER_ID"]
    session.commit()
    assert plan.user_id == app.config["TEST_USER_ID"]


def test_binding_another_user_cannot_write_foreign_rows(app, session, ana):
    from app.models import Plan

    as_ana(app, session, ana)
    plan = Plan(name="Sneaky", user_id=app.config["TEST_USER_ID"])
    session.add(plan)
    with pytest.raises(ScopeError):
        session.flush()
    session.rollback()


def test_start_workout_with_foreign_program_day_is_rejected(app, session, ana):
    catalogue = app.extensions["catalogue"]
    program = programs.create_program(session, "Tester program")
    session.commit()
    day_id = program.days[0].id
    as_ana(app, session, ana)
    with pytest.raises(ValidationError):
        training.start_workout(session, catalogue, program_day_id=day_id)
