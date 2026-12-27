"""Programs (multi-week plans) and catalogue-driven generator."""

from datetime import date

import pytest

from app.services import plan_generator, progress, programs, training
from app.services.training import NotFoundError, ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def test_program_crud_and_grid(session, catalogue):
    plan = training.create_plan(session, "Push A")
    session.commit()
    program = programs.create_program(session, "Strength Block", weeks=4,
                                      days_per_week=3, goal="strength",
                                      notes="12 weeks", start_date="2026-12-07")
    session.commit()
    assert program.id
    assert len(program.days) == 12
    day = programs.set_program_day(session, program.id, 0, 0, plan_id=plan.id,
                                   title="Push A")
    session.commit()
    assert day.plan_id == plan.id and day.title == "Push A"
    assert program.schedule_days == [0, 2, 4]
    assert programs.scheduled_date(program, 0, 0) == date(2026, 12, 7)
    assert programs.scheduled_date(program, 1, 2) == date(2026, 12, 18)
    legacy = programs.create_program(session, "Legacy", weeks=2, days_per_week=3,
                                     start_date="2026-12-07", schedule_days=None)
    session.commit()
    assert programs.scheduled_date(legacy, 1, 2) == date(2026, 12, 16)

    updated = programs.update_program(session, program.id, name="Block 1",
                                      start_date="2026-12-07")
    session.commit()
    assert updated.name == "Block 1"
    with pytest.raises(ValidationError):
        programs.create_program(session, "Bad", weeks=0)
    with pytest.raises(ValidationError):
        programs.create_program(session, "Bad", days_per_week=9)
    with pytest.raises(ValidationError):
        programs.set_program_day(session, program.id, 9, 0, plan_id=plan.id)
    with pytest.raises(ValidationError):
        programs.set_program_day(session, program.id, 0, 0, plan_id=999)

    programs.delete_program(session, program.id)
    session.commit()
    with pytest.raises(NotFoundError):
        programs.get_program(session, program.id)


def test_program_progress_calendar_and_today(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    program = programs.create_program(session, "Block", weeks=2, days_per_week=2,
                                      start_date="2026-12-07")
    session.commit()
    programs.set_program_day(session, program.id, 0, 0, plan_id=plan.id, title="Push A")
    programs.set_program_day(session, program.id, 0, 1, plan_id=plan.id, title="Push B")
    session.commit()

    # no workout yet (2 days/week defaults to Mon/Thu)
    state = programs.program_progress(session, program, today=date(2026, 12, 10))
    assert state["total"] == 4 and state["completed"] == 0
    assert any(entry["is_today"] and entry["title"] == "Push B"
               for entry in state["entries"])
    today = programs.today_schedule(session, today=date(2026, 12, 10), catalogue=catalogue)
    assert today[0]["plan_id"] == plan.id
    assert today[0]["program_name"] == "Block"

    # finish a workout scheduled on day 1
    workout = training.start_workout(session, catalogue, plan_id=plan.id)
    session.flush()
    workout.started_at = training._now().replace(year=2026, month=12, day=7)
    workout.finished_at = training._now().replace(year=2026, month=12, day=7)
    session.commit()
    state = programs.program_progress(session, program, today=date(2026, 12, 10))
    assert state["completed"] == 1
    done = [e for e in state["entries"] if e["completed"]]
    assert done[0]["scheduled_date"] == "2026-12-07"


def test_generate_program_defaults_and_constraints(catalogue):
    generated = plan_generator.generate_program(catalogue, days_per_week=3,
                                                goal="hypertrophy", home_only=True)
    assert generated["days_per_week"] == 3
    assert generated["weeks"] == 4
    assert len(generated["days"]) == 3
    titles = [day["title"] for day in generated["days"]]
    assert titles == ["Push", "Pull", "Legs"]
    ids = [ex["exercise_id"] for day in generated["days"] for ex in day["exercises"]]
    assert len(ids) == len(set(ids))  # unique where possible
    patterns = {catalogue.get(i)["pattern"] for i in ids}
    assert {"horizontal_push", "vertical_push", "vertical_pull",
            "horizontal_pull", "squat", "hinge"} <= patterns
    for day in generated["days"]:
        for exercise in day["exercises"]:
            assert exercise["sets"]
            assert all(s["reps_min"] <= s["reps_max"] for s in exercise["sets"])


def test_generate_program_filters_and_validation(catalogue):
    equipment = plan_generator.generate_program(
        catalogue, days_per_week=2, goal="strength", equipment="dumbbell",
        home_only=True, level="beginner", weeks=6)
    assert equipment["weeks"] == 6 and equipment["days_per_week"] == 2
    for day in equipment["days"]:
        for exercise in day["exercises"]:
            entry = catalogue.get(exercise["exercise_id"])
            assert "dumbbell" in entry["equipment"]
            assert entry["level"] == "beginner"
    with pytest.raises(ValidationError):
        plan_generator.generate_program(catalogue, days_per_week=8)
    with pytest.raises(ValidationError):
        plan_generator.generate_program(catalogue, goal="cardio")


def test_create_program_from_generated(session, catalogue):
    generated = plan_generator.generate_program(catalogue, days_per_week=3,
                                                goal="hypertrophy")
    program = plan_generator.create_program_from_generated(
        session, generated, catalogue, start_date="2026-12-07")
    session.commit()
    assert program.name == "3-Day Hypertrophy Program"
    assert program.start_date == date(2026, 12, 7)
    assigned = [day for day in program.days if day.plan_id is not None]
    assert len(assigned) == 3 * generated["weeks"]
    plans = training.list_plans(session)
    assert len(plans) == 3
    assert {plan.name for plan in plans} == {"Push", "Pull", "Legs"}
    assert all(plan.exercises for plan in plans)
