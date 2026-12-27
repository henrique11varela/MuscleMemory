"""Catalogue-driven weekly program generator."""

from __future__ import annotations

from core.prescriptions import default_sets

from . import training
from .programs import UNSET, clean_schedule_days, create_program, set_program_day
from .training import ValidationError

GOALS = ("hypertrophy", "strength", "endurance", "skill")

DAY_PLANS = {
    1: [("Full Body", ["squat", "horizontal_push", "horizontal_pull", "hinge", "core"])],
    2: [
        ("Full Body A", ["squat", "horizontal_push", "horizontal_pull", "core"]),
        ("Full Body B", ["hinge", "vertical_push", "vertical_pull", "core"]),
    ],
    3: [
        ("Push", ["horizontal_push", "vertical_push", "accessory", "core"]),
        ("Pull", ["vertical_pull", "horizontal_pull", "vertical_pull", "core"]),
        ("Legs", ["squat", "hinge", "lunge", "core"]),
    ],
    4: [
        ("Upper A", ["horizontal_push", "vertical_pull", "vertical_push", "horizontal_pull"]),
        ("Lower A", ["squat", "hinge", "lunge", "core"]),
        ("Upper B", ["vertical_push", "horizontal_pull", "horizontal_push", "core"]),
        ("Lower B", ["hinge", "squat", "lunge", "core"]),
    ],
    5: [
        ("Push", ["horizontal_push", "vertical_push", "accessory", "core"]),
        ("Pull", ["vertical_pull", "horizontal_pull", "vertical_pull", "core"]),
        ("Legs", ["squat", "hinge", "lunge", "core"]),
        ("Upper", ["horizontal_push", "vertical_pull", "vertical_push", "horizontal_pull"]),
        ("Lower", ["hinge", "squat", "lunge", "core"]),
    ],
    6: [
        ("Push A", ["horizontal_push", "vertical_push", "accessory", "core"]),
        ("Pull A", ["vertical_pull", "horizontal_pull", "vertical_pull", "core"]),
        ("Legs A", ["squat", "hinge", "lunge", "core"]),
        ("Push B", ["horizontal_push", "vertical_push", "accessory", "core"]),
        ("Pull B", ["vertical_pull", "horizontal_pull", "vertical_pull", "core"]),
        ("Legs B", ["hinge", "squat", "lunge", "core"]),
    ],
}


def generate_program(catalogue, days_per_week=3, goal="hypertrophy", equipment=None,
                     home_only=True, level=None, weeks=4, schedule_days=UNSET):
    try:
        days_per_week = int(days_per_week)
        weeks = int(weeks)
    except (TypeError, ValueError):
        raise ValidationError("days_per_week and weeks must be integers")
    if days_per_week not in DAY_PLANS:
        raise ValidationError("days_per_week must be between 1 and 6")
    if weeks < 1 or weeks > 52:
        raise ValidationError("weeks must be between 1 and 52")
    if goal not in GOALS:
        raise ValidationError("goal must be one of: %s" % ", ".join(GOALS))
    schedule = clean_schedule_days(schedule_days, days_per_week)
    if equipment is not None and str(equipment).strip().lower() in ("bodyweight", "none"):
        equipment = "bodyweight"

    used = set()
    days = []
    for day_title, patterns in DAY_PLANS[days_per_week]:
        exercises = []
        for pattern in patterns:
            candidates = catalogue.search(
                "", pattern=pattern, equipment=equipment, home_only=home_only,
                level=level, limit=0)
            candidates = [entry for entry in candidates if entry.get("curated")]
            if not candidates:
                continue
            choice = next((entry for entry in candidates
                           if entry["id"] not in used), candidates[0])
            used.add(choice["id"])
            exercises.append({
                "exercise_id": choice["id"],
                "tracking": choice.get("tracking", "weight_reps"),
                "sets": default_sets(choice, goal),
            })
        days.append({"day_index": len(days), "title": day_title, "exercises": exercises})
    goal_label = goal.replace("_", " ").title()
    return {
        "name": "%d-Day %s Program" % (days_per_week, goal_label),
        "goal": goal,
        "weeks": weeks,
        "days_per_week": days_per_week,
        "schedule_days": schedule,
        "days": days,
    }


def create_program_from_generated(session, generated, catalogue, start_date=None):
    program = create_program(
        session, generated["name"], weeks=generated["weeks"],
        days_per_week=generated["days_per_week"], goal=generated.get("goal", "hypertrophy"),
        notes="Generated from the exercise catalogue", start_date=start_date,
        schedule_days=generated.get("schedule_days", UNSET))
    for day in generated["days"]:
        plan = training.create_plan(session, day["title"], notes=generated["name"])
        for exercise in day["exercises"]:
            training.add_plan_exercise(
                session, plan.id, exercise["exercise_id"], catalogue,
                sets=exercise.get("sets"), goal=generated.get("goal", "hypertrophy"))
        session.flush()
        for week_index in range(generated["weeks"]):
            set_program_day(session, program.id, week_index, day["day_index"],
                            plan_id=plan.id, title=day["title"])
    session.flush()
    return program
