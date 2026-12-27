"""Default (starter) plan templates shipped with the app."""

from __future__ import annotations

from . import training
from .training import NotFoundError

DEFAULT_PLANS = (
    {
        "slug": "arms",
        "name": "Arms",
        "notes": "Biceps and triceps; swap dumbbells for bands if needed.",
        "exercises": (
            {"exercise_id": "chin_up"},
            {"exercise_id": "bench_dip"},
            {"exercise_id": "diamond_push_up"},
            {"exercise_id": "db_biceps_curl"},
            {"exercise_id": "db_triceps_extension"},
        ),
    },
    {
        "slug": "core",
        "name": "Core",
        "notes": "Bodyweight core circuit.",
        "exercises": (
            {"exercise_id": "plank"},
            {"exercise_id": "dead_bug"},
            {"exercise_id": "leg_raise"},
            {"exercise_id": "bicycle_crunch"},
            {"exercise_id": "russian_twist"},
        ),
    },
    {
        "slug": "legs",
        "name": "Legs",
        "notes": "Bodyweight lower body.",
        "exercises": (
            {"exercise_id": "bodyweight_squat"},
            {"exercise_id": "reverse_lunge"},
            {"exercise_id": "glute_bridge"},
            {"exercise_id": "single_leg_rdl"},
            {"exercise_id": "calf_raise"},
        ),
    },
    {
        "slug": "full_body",
        "name": "Full Body",
        "notes": "Bodyweight full-body session.",
        "exercises": (
            {"exercise_id": "bodyweight_squat"},
            {"exercise_id": "push_up"},
            {"exercise_id": "towel_row"},
            {"exercise_id": "glute_bridge"},
            {"exercise_id": "plank"},
        ),
    },
)

_BY_SLUG = {item["slug"]: item for item in DEFAULT_PLANS}


def get_template(slug):
    template = _BY_SLUG.get(slug)
    if template is None:
        raise NotFoundError("unknown starter plan: %s" % slug)
    return template


def list_templates(catalogue):
    templates = []
    for item in DEFAULT_PLANS:
        names = []
        for entry in item["exercises"]:
            found = catalogue.get(entry["exercise_id"])
            names.append(found["name"] if found else entry["exercise_id"])
        templates.append({
            "slug": item["slug"],
            "name": item["name"],
            "notes": item["notes"],
            "exercises": names,
            "exercise_count": len(names),
        })
    return templates


def add_default_plan(session, catalogue, slug):
    template = get_template(slug)
    plan = training.create_plan(session, template["name"], notes=template["notes"])
    for entry in template["exercises"]:
        training.add_plan_exercise(
            session, plan.id, entry["exercise_id"], catalogue,
            rest_seconds=entry.get("rest_seconds", 90))
    session.flush()
    return plan


def seed_default_plans(session, catalogue):
    existing = {plan.name for plan in training.list_plans(session)}
    created = []
    for item in DEFAULT_PLANS:
        if item["name"] in existing:
            continue
        created.append(add_default_plan(session, catalogue, item["slug"]))
    session.flush()
    return created
