"""Custom exercises and favorites merged with the catalogue library."""

from __future__ import annotations

import re

from core.catalogue import search as catalogue_search

from ..models import CustomExercise, ExerciseFavorite, Workout, WorkoutExercise
from .training import NotFoundError, ValidationError

ALLOWED_PATTERNS = {
    "horizontal_push", "vertical_push", "horizontal_pull", "vertical_pull",
    "squat", "hinge", "lunge", "carry", "core", "mobility", "conditioning",
    "skill", "accessory",
}
ALLOWED_LEVELS = {"beginner", "intermediate", "advanced"}
ALLOWED_MECHANICS = {"compound", "isolation", "static"}
ALLOWED_TRACKING = {"weight_reps", "reps", "duration", "distance"}
ALLOWED_EQUIPMENT = {
    "pull_up_bar", "rings", "dip_bars", "resistance_band", "dumbbell",
    "kettlebell", "barbell", "bench", "chair", "wall", "ab_wheel",
    "jump_rope", "mat", "step",
}

UNSET = object()


def _slugify(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_") or "exercise"


def _public_id(slug):
    return "custom_%s" % slug


def _clean_name(name):
    value = str(name or "").strip()
    if not value:
        raise ValidationError("name is required")
    if len(value) > 120:
        raise ValidationError("name must be 120 characters or fewer")
    return value


def _clean_list(value, name):
    if value is None:
        return []
    if isinstance(value, str):
        items = [part.strip() for part in value.split(",") if part.strip()]
    elif isinstance(value, (list, tuple)):
        items = [str(part).strip() for part in value if str(part).strip()]
    else:
        raise ValidationError("%s must be a list" % name)
    return items


def custom_to_entry(row):
    return {
        "id": _public_id(row.slug),
        "slug": row.slug,
        "name": row.name,
        "pattern": row.pattern,
        "primaryMuscles": list(row.primary_muscles or []),
        "secondaryMuscles": list(row.secondary_muscles or []),
        "equipment": list(row.equipment or []),
        "homeFriendly": not bool(row.equipment and not (set(row.equipment) & {
            "resistance_band", "dumbbell", "kettlebell", "bench", "chair",
            "wall", "mat", "step", "pull_up_bar", "ab_wheel", "jump_rope",
        })),
        "unilateral": False,
        "level": row.level,
        "mechanics": row.mechanics,
        "tracking": row.tracking,
        "cues": list(row.instructions or [row.notes or row.name]),
        "commonMistakes": [],
        "regressions": [],
        "progressions": [],
        "sets": {},
        "safety": [],
        "tags": ["custom"],
        "sources": ["custom"],
        "curated": True,
        "custom": True,
        "notes": row.notes,
        "archived": bool(row.archived),
        "media": [],
    }


def custom_to_dict(row):
    return {
        "id": row.id,
        "exercise_id": _public_id(row.slug),
        "slug": row.slug,
        "name": row.name,
        "pattern": row.pattern,
        "primaryMuscles": list(row.primary_muscles or []),
        "secondaryMuscles": list(row.secondary_muscles or []),
        "equipment": list(row.equipment or []),
        "tracking": row.tracking,
        "level": row.level,
        "mechanics": row.mechanics,
        "instructions": list(row.instructions or []),
        "notes": row.notes,
        "archived": bool(row.archived),
        "created_at": row.created_at.isoformat(timespec="seconds") + "Z"
        if row.created_at else None,
    }


def list_custom_exercises(session, include_archived=False):
    query = session.query(CustomExercise)
    if not include_archived:
        query = query.filter(CustomExercise.archived.is_(False))
    return query.order_by(CustomExercise.name.asc(), CustomExercise.id.asc()).all()


def get_custom_exercise(session, row_id):
    row = session.get(CustomExercise, row_id)
    if row is None:
        raise NotFoundError("custom exercise not found")
    return row


def get_custom_by_public_id(session, exercise_id):
    if not isinstance(exercise_id, str) or not exercise_id.startswith("custom_"):
        return None
    slug = exercise_id[len("custom_"):]
    return session.query(CustomExercise).filter(CustomExercise.slug == slug).first()


def create_custom_exercise(session, name, pattern="accessory", primary_muscles=None,
                           secondary_muscles=None, equipment=None,
                           tracking="weight_reps", level="beginner",
                           mechanics="compound", instructions=None, notes="",
                           archived=False):
    clean_name = _clean_name(name)
    if pattern not in ALLOWED_PATTERNS:
        raise ValidationError("unknown pattern: %s" % pattern)
    if level not in ALLOWED_LEVELS:
        raise ValidationError("unknown level: %s" % level)
    if mechanics not in ALLOWED_MECHANICS:
        raise ValidationError("unknown mechanics: %s" % mechanics)
    if tracking not in ALLOWED_TRACKING:
        raise ValidationError("unknown tracking: %s" % tracking)
    muscles = _clean_list(primary_muscles, "primaryMuscles")
    if not muscles:
        raise ValidationError("at least one primary muscle is required")
    equipment = _clean_list(equipment, "equipment")
    for item in equipment:
        if item not in ALLOWED_EQUIPMENT:
            raise ValidationError("unknown equipment: %s" % item)
    base_slug = _slugify(clean_name)
    slug = base_slug
    counter = 2
    while session.query(CustomExercise).filter(CustomExercise.slug == slug).first():
        slug = "%s_%d" % (base_slug, counter)
        counter += 1
    row = CustomExercise(
        slug=slug,
        name=clean_name,
        pattern=pattern,
        primary_muscles=muscles,
        secondary_muscles=_clean_list(secondary_muscles, "secondaryMuscles"),
        equipment=equipment,
        tracking=tracking,
        level=level,
        mechanics=mechanics,
        instructions=_clean_list(instructions, "instructions"),
        notes=str(notes or ""),
        archived=bool(archived),
    )
    session.add(row)
    session.flush()
    return row


def update_custom_exercise(session, row_id, name=UNSET, pattern=UNSET,
                           primary_muscles=UNSET, secondary_muscles=UNSET,
                           equipment=UNSET, tracking=UNSET, level=UNSET,
                           mechanics=UNSET, instructions=UNSET, notes=UNSET):
    row = get_custom_exercise(session, row_id)
    if name is not UNSET:
        row.name = _clean_name(name)
    if pattern is not UNSET:
        if pattern not in ALLOWED_PATTERNS:
            raise ValidationError("unknown pattern: %s" % pattern)
        row.pattern = pattern
    if primary_muscles is not UNSET:
        muscles = _clean_list(primary_muscles, "primaryMuscles")
        if not muscles:
            raise ValidationError("at least one primary muscle is required")
        row.primary_muscles = muscles
    if secondary_muscles is not UNSET:
        row.secondary_muscles = _clean_list(secondary_muscles, "secondaryMuscles")
    if equipment is not UNSET:
        items = _clean_list(equipment, "equipment")
        for item in items:
            if item not in ALLOWED_EQUIPMENT:
                raise ValidationError("unknown equipment: %s" % item)
        row.equipment = items
    if tracking is not UNSET:
        if tracking not in ALLOWED_TRACKING:
            raise ValidationError("unknown tracking: %s" % tracking)
        row.tracking = tracking
    if level is not UNSET:
        if level not in ALLOWED_LEVELS:
            raise ValidationError("unknown level: %s" % level)
        row.level = level
    if mechanics is not UNSET:
        if mechanics not in ALLOWED_MECHANICS:
            raise ValidationError("unknown mechanics: %s" % mechanics)
        row.mechanics = mechanics
    if instructions is not UNSET:
        row.instructions = _clean_list(instructions, "instructions")
    if notes is not UNSET:
        row.notes = str(notes or "")
    session.flush()
    return row


def set_custom_archived(session, row_id, archived=True):
    row = get_custom_exercise(session, row_id)
    row.archived = bool(archived)
    session.flush()
    return row


def list_favorites(session):
    return [fav.exercise_id for fav in
            session.query(ExerciseFavorite).order_by(ExerciseFavorite.created_at.desc())]


def is_favorite(session, exercise_id):
    return session.query(ExerciseFavorite).filter(
        ExerciseFavorite.exercise_id == exercise_id).first() is not None


def toggle_favorite(session, exercise_id):
    existing = session.query(ExerciseFavorite).filter(
        ExerciseFavorite.exercise_id == exercise_id).first()
    if existing is not None:
        session.delete(existing)
        session.flush()
        return False
    session.add(ExerciseFavorite(exercise_id=exercise_id))
    session.flush()
    return True


def set_favorite(session, exercise_id, favorite=True):
    existing = session.query(ExerciseFavorite).filter(
        ExerciseFavorite.exercise_id == exercise_id).first()
    if favorite and existing is None:
        session.add(ExerciseFavorite(exercise_id=exercise_id))
    elif not favorite and existing is not None:
        session.delete(existing)
    session.flush()
    return bool(favorite)


def recent_exercise_ids(session, limit=8):
    rows = (session.query(WorkoutExercise.exercise_id)
            .join(Workout, WorkoutExercise.workout_id == Workout.id)
            .order_by(Workout.started_at.desc(), Workout.id.desc(),
                      WorkoutExercise.position.asc(), WorkoutExercise.id.asc())
            .all())
    ids = []
    for (exercise_id,) in rows:
        if exercise_id in ids:
            continue
        ids.append(exercise_id)
        if limit and len(ids) >= limit:
            break
    return ids


def _resolve_entries(session, catalogue, ids):
    entries = []
    for exercise_id in ids:
        entry = get_library_exercise(session, catalogue, exercise_id)
        if entry is None or entry.get("archived"):
            continue
        entries.append(entry)
    return entries


def favorite_exercises(session, catalogue):
    return _resolve_entries(session, catalogue, list_favorites(session))


def recent_exercises(session, catalogue, limit=8):
    return _resolve_entries(session, catalogue, recent_exercise_ids(session, limit=limit))


def picker_suggestions(session, catalogue, limit=8):
    entries = []
    seen = set()
    for entry in favorite_exercises(session, catalogue):
        if entry["id"] not in seen:
            seen.add(entry["id"])
            entries.append(entry)
    for entry in recent_exercises(session, catalogue, limit=limit):
        if entry["id"] not in seen:
            seen.add(entry["id"])
            entries.append(entry)
    return entries[:max(limit, 8)]


def library_entries(session, catalogue, include_archived=False):
    entries = list(catalogue.entries)
    for row in list_custom_exercises(session, include_archived=include_archived):
        entries.append(custom_to_entry(row))
    return entries


def search_library(session, catalogue, query="", muscle=None, equipment=None,
                   pattern=None, level=None, curated_only=True, home_only=False,
                   any_term=False, limit=5, favorites_only=False, include_custom=True):
    entries = list(catalogue.entries)
    if include_custom:
        for row in list_custom_exercises(session):
            entries.append(custom_to_entry(row))
    if favorites_only:
        favorites = set(list_favorites(session))
        entries = [entry for entry in entries if entry["id"] in favorites]
    return catalogue_search(
        entries, query, muscle=muscle, equipment=equipment, pattern=pattern,
        level=level, curated_only=curated_only, home_only=home_only,
        any_term=any_term, limit=limit)


def get_library_exercise(session, catalogue, exercise_id):
    entry = catalogue.get(exercise_id)
    if entry is not None:
        return entry
    row = get_custom_by_public_id(session, exercise_id)
    if row is None:
        return None
    return custom_to_entry(row)


def related_library_entries(session, catalogue, exercise_id):
    entry = get_library_exercise(session, catalogue, exercise_id) or {}
    def resolve(ids):
        resolved = []
        for item_id in ids or []:
            found = get_library_exercise(session, catalogue, item_id)
            if found:
                resolved.append(found)
        return resolved
    if entry.get("custom"):
        return {"regressions": [], "progressions": []}
    return {
        "regressions": resolve(entry.get("regressions")),
        "progressions": resolve(entry.get("progressions")),
    }
