"""Progress aggregates: overview, calendar, charts, muscles and PRs."""

from datetime import date, datetime

import pytest

from app.services import progress, training
from app.services.training import ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _workout(session, catalogue, day, exercise_id, sets):
    workout = training.start_workout(session, catalogue)
    session.flush()
    workout.started_at = datetime(day.year, day.month, day.day, 10, 0, 0)
    workout.finished_at = datetime(day.year, day.month, day.day, 10, 45, 0)
    exercise = training.add_workout_exercise(session, workout.id, exercise_id, catalogue)
    for index, payload in enumerate(sets):
        training.update_workout_set(session, exercise.sets[index].id, **payload)
    session.commit()
    return workout


def test_overview_weekly_goal_and_streak(session, catalogue):
    # today Wednesday 2026-12-09; week starts Monday 2026-12-07
    _workout(session, catalogue, date(2026, 12, 9), "push_up", [
        {"weight": 50, "reps": 10, "completed": True},
        {"weight": 50, "reps": 8, "completed": True, "set_type": "warmup"},
    ])
    _workout(session, catalogue, date(2026, 12, 8), "bodyweight_squat", [
        {"weight": 80, "reps": 5, "completed": True},
    ])
    _workout(session, catalogue, date(2026, 12, 1), "push_up", [
        {"weight": 40, "reps": 10, "completed": True},
    ])
    data = progress.overview(session, today=date(2026, 12, 9))
    assert data["workouts"] == 3
    assert data["sets"] == 3
    assert data["volume"] == 50 * 10 + 80 * 5 + 40 * 10
    assert data["weekly_workouts"] == 2
    assert data["weekly_goal"] == 4
    assert data["weekly_progress"] == 0.5
    assert data["this_week_volume"] == 900
    assert data["last_week_volume"] == 400
    assert data["streak_weeks"] == 2
    assert data["duration_seconds"] == 3 * 45 * 60


def test_weekly_series(session, catalogue):
    _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 50, "reps": 10, "completed": True}])
    _workout(session, catalogue, date(2026, 12, 1), "push_up", [
        {"weight": 40, "reps": 10, "completed": True}])
    series = progress.weekly_series(session, weeks=3, today=date(2026, 12, 9))
    assert len(series) == 3
    assert series[-1]["week_start"] == "2026-12-07"
    assert series[-1]["workouts"] == 1
    assert series[-1]["volume"] == 500
    assert series[-2]["volume"] == 400


def test_calendar_month(session, catalogue):
    _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 50, "reps": 10, "completed": True}])
    calendar = progress.calendar_month(session, 2026, 12)
    assert calendar["month_days"] == 31
    assert calendar["first_weekday"] == 1  # 2026-12-01 is Tuesday
    day8 = next(day for day in calendar["days"] if day["day"] == 8)
    assert day8["workouts"][0]["name"] == "Workout"
    assert day8["volume"] == 500
    day7 = next(day for day in calendar["days"] if day["day"] == 7)
    assert day7["workouts"] == []


def test_muscle_distribution(session, catalogue):
    _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 50, "reps": 10, "completed": True},
        {"weight": 50, "reps": 8, "completed": True},
        {"weight": 99, "reps": 1, "completed": True, "set_type": "warmup"},
    ])
    distribution = progress.muscle_distribution(session, catalogue, days=30,
                                                today=date(2026, 12, 9))
    by_muscle = {item["muscle"]: item for item in distribution}
    assert by_muscle["chest"]["sets"] == 2
    assert by_muscle["chest"]["volume"] == 900.0
    assert "triceps" in by_muscle


def test_exercise_chart_metrics_and_range(session, catalogue):
    _workout(session, catalogue, date(2026, 10, 1), "push_up", [
        {"weight": 40, "reps": 10, "completed": True}])
    _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 50, "reps": 8, "completed": True},
        {"weight": 55, "reps": 5, "completed": True},
    ])
    chart = progress.exercise_chart(session, "push_up", metric="1rm",
                                    range_key="all", today=date(2026, 12, 9))
    assert chart["metric"] == "1rm"
    assert [p["date"] for p in chart["points"]] == ["2026-10-01", "2026-12-08"]
    assert chart["points"][1]["value"] == round(55 * (1 + 5 / 30), 1)

    volume = progress.exercise_chart(session, "push_up", metric="volume",
                                     range_key="1m", today=date(2026, 12, 9))
    assert [p["value"] for p in volume["points"]] == [50 * 8 + 55 * 5]
    assert progress.exercise_chart(session, "push_up", metric="max_weight",
                                   range_key="all", today=date(2026, 12, 9))["points"][-1]["value"] == 55
    assert progress.exercise_chart(session, "push_up", metric="reps",
                                   range_key="all", today=date(2026, 12, 9))["points"][-1]["value"] == 13
    assert progress.exercise_chart(session, "push_up", metric="sets",
                                   range_key="all", today=date(2026, 12, 9))["points"][-1]["value"] == 2
    with pytest.raises(ValidationError):
        progress.exercise_chart(session, "push_up", metric="bogus")
    with pytest.raises(ValidationError):
        progress.exercise_chart(session, "push_up", range_key="5y")


def test_personal_records_and_workout_prs(session, catalogue):
    first = _workout(session, catalogue, date(2026, 12, 1), "push_up", [
        {"weight": 60, "reps": 8, "completed": True}])
    records = progress.personal_records(session, catalogue)
    assert records[0]["exercise_id"] == "push_up"
    assert records[0]["heaviest_weight"] == 60
    assert records[0]["name"] == "Push-Up"
    assert progress.workout_prs(session, first.id)[0]["type"] in {
        "heaviest_weight", "best_reps", "best_1rm"}

    second = _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 65, "reps": 8, "completed": True}])
    prs = progress.workout_prs(session, second.id)
    types = {pr["type"]: pr for pr in prs}
    assert types["heaviest_weight"]["value"] == 65
    assert types["heaviest_weight"]["previous"] == 60
    assert "best_reps" not in types or types["best_reps"]["value"] > 8

    # duration/distance PRs
    third = _workout(session, catalogue, date(2026, 12, 9), "plank", [
        {"duration_seconds": 60, "completed": True}])
    duration_prs = progress.workout_prs(session, third.id)
    assert any(pr["type"] == "best_duration_seconds" and pr["value"] == 60
               for pr in duration_prs)
