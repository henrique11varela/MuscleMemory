"""Server-rendered pages."""

from __future__ import annotations

from flask import Blueprint, current_app, redirect, render_template, request, url_for

from ..services import library, progress, programs, settings as settings_service, training

pages = Blueprint("pages", __name__)

PAGE_SIZE = 24


def _catalogue():
    return current_app.extensions["catalogue"]


def _session():
    return current_app.extensions["db"].session


def _is_fresh_install(session, current_settings):
    if current_settings.get("onboarding_done"):
        return False
    from ..models import CustomExercise, Measurement, Plan, Program, Workout
    for model in (Plan, Workout, Measurement, CustomExercise, Program):
        if session.query(model).first() is not None:
            return False
    return True


@pages.get("/")
def home():
    catalogue = _catalogue()
    session = _session()
    current_settings = settings_service.get_settings(session)
    if _is_fresh_install(session, current_settings):
        return redirect(url_for("features.welcome"))
    active = training.active_workout(session)
    plans = training.list_plans(session)
    return render_template(
        "index.html",
        stats=catalogue.stats(),
        featured=catalogue.search("push-up", limit=3),
        active_workout=training.workout_to_dict(active, catalogue) if active else None,
        plans=[training.plan_to_dict(plan) for plan in plans[:3]],
        today_schedule=programs.today_schedule(session, catalogue=catalogue),
    )


@pages.get("/exercises")
def exercises():
    catalogue = _catalogue()
    query = request.args.get("q", "").strip()
    muscle = request.args.get("muscle") or None
    equipment = request.args.get("equipment") or None
    pattern = request.args.get("pattern") or None
    level = request.args.get("level") or None
    home_only = request.args.get("home") == "1"

    session = _session()
    favorites_only = request.args.get("favorites") == "1"
    matched = library.search_library(
        session, catalogue, query, muscle=muscle, equipment=equipment,
        pattern=pattern, level=level, home_only=home_only,
        any_term=request.args.get("any") == "1", limit=0,
        favorites_only=favorites_only)
    results = matched[:PAGE_SIZE] if PAGE_SIZE else matched
    favorites = set(library.list_favorites(session))
    return render_template(
        "exercises.html",
        results=results,
        total=len(matched),
        facets=catalogue.facets(),
        filters={"q": query, "muscle": muscle, "equipment": equipment,
                 "pattern": pattern, "level": level, "home": home_only,
                 "favorites": favorites_only},
        favorites=favorites,
    )


@pages.get("/exercises/<exercise_id>")
def exercise_detail(exercise_id):
    catalogue = _catalogue()
    session = _session()
    entry = library.get_library_exercise(session, catalogue, exercise_id)
    if not entry:
        return render_template("404.html", exercise_id=exercise_id), 404
    custom_row = None
    if entry.get("custom"):
        custom_row = library.get_custom_by_public_id(session, exercise_id)
    metric = request.args.get("metric", "1rm")
    range_key = request.args.get("range", "all")
    try:
        chart = progress.exercise_chart(session, exercise_id, metric=metric,
                                        range_key=range_key)
    except Exception:
        metric, range_key = "1rm", "all"
        chart = progress.exercise_chart(session, exercise_id, metric=metric,
                                        range_key=range_key)
    return render_template(
        "exercise.html",
        exercise=entry,
        related=library.related_library_entries(session, catalogue, exercise_id),
        history=training.exercise_history(session, exercise_id),
        plans=training.list_plans(session),
        used_in_plans=training.plans_containing_exercise(session, exercise_id),
        is_favorite=library.is_favorite(session, exercise_id),
        custom_row=custom_row,
        chart=chart,
        chart_metric=metric,
        chart_range=range_key,
        chart_metrics=progress.CHART_METRICS,
        chart_ranges=list(progress.RANGES.keys()),
    )


@pages.get("/offline")
def offline():
    return render_template("offline.html")
