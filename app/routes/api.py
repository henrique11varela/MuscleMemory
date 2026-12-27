"""JSON API consumed by the PWA."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..services import library

api = Blueprint("api", __name__)

MAX_LIMIT = 200


def _catalogue():
    return current_app.extensions["catalogue"]


@api.get("/exercises")
def list_exercises():
    catalogue = _catalogue()
    try:
        limit = int(request.args.get("limit", 20))
    except ValueError:
        limit = 20
    limit = max(1, min(limit, MAX_LIMIT))

    filters = dict(
        muscle=request.args.get("muscle") or None,
        equipment=request.args.get("equipment") or None,
        pattern=request.args.get("pattern") or None,
        level=request.args.get("level") or None,
        home_only=request.args.get("home") == "1",
        any_term=request.args.get("any") == "1",
    )
    query = request.args.get("q", "")
    session = current_app.extensions["db"].session
    if request.args.get("recent") == "1" or request.args.get("sort") == "recent":
        entries = library.recent_exercises(session, catalogue, limit=limit)
        return jsonify({
            "count": len(entries),
            "limit": limit,
            "results": entries,
            "facets": catalogue.facets(),
        })
    matched = library.search_library(
        session, catalogue, query, limit=0,
        favorites_only=request.args.get("favorites") == "1", **filters)
    return jsonify({
        "count": len(matched),
        "limit": limit,
        "results": matched[:limit],
        "facets": catalogue.facets(),
    })


@api.get("/exercises/<exercise_id>")
def get_exercise(exercise_id):
    session = current_app.extensions["db"].session
    entry = library.get_library_exercise(session, _catalogue(), exercise_id)
    if not entry:
        return jsonify({"error": "not found", "id": exercise_id}), 404
    return jsonify(entry)


@api.get("/stats")
def stats():
    return jsonify(_catalogue().stats())
