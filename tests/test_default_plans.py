"""Default (starter) plan templates: definitions, adding and seeding."""

import pytest

from app.services import default_plans, training
from app.services.training import NotFoundError


@pytest.fixture()
def session(app):
    db_session = app.extensions["db"].session
    yield db_session
    db_session.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def test_templates_cover_expected_plan_categories():
    slugs = [item["slug"] for item in default_plans.DEFAULT_PLANS]
    assert slugs == ["arms", "core", "legs", "full_body"]
    names = [item["name"] for item in default_plans.DEFAULT_PLANS]
    assert names == ["Arms", "Core", "Legs", "Full Body"]
    for item in default_plans.DEFAULT_PLANS:
        assert item["notes"].strip()
        assert len(item["exercises"]) >= 4


def test_every_template_exercise_exists_and_is_curated(catalogue):
    for item in default_plans.DEFAULT_PLANS:
        seen = set()
        for entry in item["exercises"]:
            exercise_id = entry["exercise_id"]
            assert exercise_id not in seen, "duplicate in %s" % item["slug"]
            seen.add(exercise_id)
            found = catalogue.get(exercise_id)
            assert found is not None, exercise_id
            assert found.get("curated") is True, exercise_id


def test_list_templates_resolves_names(catalogue):
    templates = default_plans.list_templates(catalogue)
    assert [item["slug"] for item in templates] == ["arms", "core", "legs", "full_body"]
    core = templates[1]
    assert core["name"] == "Core"
    assert core["exercise_count"] == len(core["exercises"])
    assert "Plank" in core["exercises"]
    assert core["notes"]


def test_add_default_plan_creates_plan_with_ordered_exercises(session, catalogue):
    plan = default_plans.add_default_plan(session, catalogue, "legs")
    session.commit()
    assert plan.name == "Legs"
    assert plan.notes
    stored = training.get_plan(session, plan.id)
    assert [exercise.exercise_id for exercise in training._sorted_exercises(stored)] == [
        entry["exercise_id"]
        for entry in next(item for item in default_plans.DEFAULT_PLANS
                          if item["slug"] == "legs")["exercises"]
    ]
    for exercise in stored.exercises:
        assert exercise.sets, exercise.exercise_id
        assert exercise.tracking


def test_add_default_plan_rejects_unknown_slug(session, catalogue):
    with pytest.raises(NotFoundError):
        default_plans.add_default_plan(session, catalogue, "nope")


def test_add_default_plan_can_be_added_twice(session, catalogue):
    first = default_plans.add_default_plan(session, catalogue, "core")
    second = default_plans.add_default_plan(session, catalogue, "core")
    session.commit()
    assert first.id != second.id
    assert len(training.list_plans(session)) == 2


def test_seed_default_plans_creates_missing_and_is_idempotent(session, catalogue):
    created = default_plans.seed_default_plans(session, catalogue)
    session.commit()
    assert len(created) == 4
    assert [plan.name for plan in training.list_plans(session)] == [
        "Arms", "Core", "Full Body", "Legs"]
    again = default_plans.seed_default_plans(session, catalogue)
    session.commit()
    assert again == []
    assert len(training.list_plans(session)) == 4
