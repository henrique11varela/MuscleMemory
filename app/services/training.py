"""Plans (routines), workouts (sessions), set logging, history and PRs."""

from __future__ import annotations

import math
from datetime import datetime, timezone

from core.prescriptions import default_sets

from ..models import (
    Plan,
    PlanExercise,
    PlanSet,
    ProgramDay,
    Workout,
    WorkoutExercise,
    WorkoutSet,
)

UNSET = object()

SET_TYPES = ("normal", "warmup", "drop", "failure", "amrap")
TRACKING_MODES = ("weight_reps", "reps", "duration", "distance")


class TrainingError(Exception):
    status = 400

    def __init__(self, message):
        self.message = message
        super().__init__(message)


class ValidationError(TrainingError):
    status = 422


class NotFoundError(TrainingError):
    status = 404


class ConflictError(TrainingError):
    status = 409

    def __init__(self, message, active_id=None):
        super().__init__(message)
        self.active_id = active_id


# --------------------------------------------------------------------------- #
# helpers


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(value):
    if value is None:
        return None
    return value.isoformat(timespec="seconds") + "Z"


def _clean_name(name):
    if name is None:
        raise ValidationError("name is required")
    value = str(name).strip()
    if not value:
        raise ValidationError("name is required")
    if len(value) > 80:
        raise ValidationError("name must be 80 characters or fewer")
    return value


def _clean_notes(notes):
    return "" if notes is None else str(notes)


def _clean_rest(value):
    if value is None or value == "":
        return 90
    if isinstance(value, bool):
        raise ValidationError("rest_seconds must be an integer")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError("rest_seconds must be an integer")
    if number < 0 or number > 3600:
        raise ValidationError("rest_seconds must be between 0 and 3600")
    return number


def _clean_weight(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("weight must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError("weight must be a number")
    if math.isnan(number) or math.isinf(number):
        raise ValidationError("weight must be a number")
    if number < 0:
        raise ValidationError("weight cannot be negative")
    return number


def _clean_reps(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("reps must be a whole number")
    try:
        if isinstance(value, float):
            if not value.is_integer():
                raise ValueError
            number = int(value)
        elif isinstance(value, str):
            number = int(value.strip())
        else:
            number = int(value)
    except (TypeError, ValueError):
        raise ValidationError("reps must be a whole number")
    if number < 1:
        raise ValidationError("reps must be at least 1")
    return number


def _clean_rpe(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("rpe must be a number between 1 and 10")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError("rpe must be a number between 1 and 10")
    if math.isnan(number) or math.isinf(number) or number < 1 or number > 10:
        raise ValidationError("rpe must be between 1 and 10")
    return number


def _clean_bool(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "on", "yes")
    return bool(value)


def _clean_set_type(value):
    if value is None or value == "":
        return "normal"
    text = str(value).strip().lower()
    if text not in SET_TYPES:
        raise ValidationError("set_type must be one of: %s" % ", ".join(SET_TYPES))
    return text


def _clean_tracking(value):
    if value is None or value == "":
        return "weight_reps"
    text = str(value).strip().lower()
    if text not in TRACKING_MODES:
        raise ValidationError("tracking must be one of: %s" % ", ".join(TRACKING_MODES))
    return text


def _clean_duration(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("duration_seconds must be a whole number")
    try:
        number = int(float(str(value).strip()))
    except (TypeError, ValueError):
        raise ValidationError("duration_seconds must be a whole number")
    if number < 1:
        raise ValidationError("duration_seconds must be at least 1")
    return number


def _clean_distance(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("distance_m must be a number")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError("distance_m must be a number")
    if math.isnan(number) or math.isinf(number):
        raise ValidationError("distance_m must be a number")
    if number < 0:
        raise ValidationError("distance_m cannot be negative")
    return number


def _clean_superset(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        raise ValidationError("superset_group must be a positive integer")
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError("superset_group must be a positive integer")
    if number < 1:
        raise ValidationError("superset_group must be a positive integer")
    return number


def _clean_datetime(value):
    if value is UNSET:
        return UNSET
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValidationError("invalid datetime: %s" % value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _clean_target(item):
    if not isinstance(item, dict):
        raise ValidationError("each target set must be an object")
    raw_min = item.get("reps_min", UNSET)
    if raw_min is UNSET or raw_min is None or raw_min == "":
        raise ValidationError("reps_min is required")
    reps_min = _clean_reps(raw_min)
    raw_max = item.get("reps_max", UNSET)
    if raw_max is UNSET or raw_max is None or raw_max == "":
        reps_max = reps_min
    else:
        reps_max = _clean_reps(raw_max)
    if reps_max < reps_min:
        raise ValidationError("reps_max must be greater than or equal to reps_min")
    weight = _clean_weight(item.get("weight"))
    per_side = _clean_bool(item.get("per_side", False))
    set_type = _clean_set_type(item.get("set_type"))
    rpe = _clean_rpe(item.get("rpe"))
    if rpe is UNSET:
        rpe = None
    return {
        "reps_min": reps_min,
        "reps_max": reps_max,
        "weight": weight,
        "per_side": per_side,
        "set_type": set_type,
        "rpe": rpe,
    }


def _entry(catalogue, exercise_id):
    if not isinstance(exercise_id, str) or not exercise_id.strip():
        raise ValidationError("exercise_id is required")
    entry = catalogue.get(exercise_id) if catalogue is not None else None
    if entry is None:
        raise ValidationError("unknown exercise: %s" % exercise_id)
    return entry


def _sorted_exercises(parent):
    return sorted(parent.exercises, key=lambda e: (e.position, e.id or 0))


def _sorted_sets(exercise):
    return sorted(exercise.sets, key=lambda s: (s.position, s.id or 0))


def _renumber(items):
    for index, item in enumerate(items):
        item.position = index


def _require_active(workout):
    if workout.finished_at is not None:
        raise ConflictError("workout is finished")


def _superset_labels(exercises):
    """Map exercise index -> A1/A2... label for non-null superset groups."""
    labels = {}
    group_letters = {}
    counts = {}
    next_letter = 0
    for index, exercise in enumerate(exercises):
        group = exercise.superset_group
        if group is None:
            continue
        if group not in group_letters:
            group_letters[group] = chr(ord("A") + next_letter)
            next_letter += 1
            counts[group] = 0
        counts[group] += 1
        labels[index] = "%s%d" % (group_letters[group], counts[group])
    return labels


def _superset_parent(exercise):
    if isinstance(exercise, PlanExercise):
        return exercise.plan
    if isinstance(exercise, WorkoutExercise):
        return exercise.workout
    raise ValidationError("exercise must belong to a plan or workout")


def _next_superset_group(exercises):
    return max([e.superset_group or 0 for e in exercises] + [0]) + 1


def _touch_superset_parent(parent):
    if hasattr(parent, "updated_at"):
        parent.updated_at = _now()


def _normalise_superset_groups(parent):
    """Clear groups with fewer than two members or non-contiguous members."""
    ordered = _sorted_exercises(parent)
    groups = {}
    for index, exercise in enumerate(ordered):
        group = exercise.superset_group
        if group is not None:
            groups.setdefault(group, []).append(index)
    invalid = set()
    for group, indices in groups.items():
        if len(indices) < 2 or indices != list(range(indices[0], indices[0] + len(indices))):
            invalid.add(group)
    changed = False
    for exercise in ordered:
        if exercise.superset_group in invalid:
            exercise.superset_group = None
            changed = True
    if changed:
        _touch_superset_parent(parent)
    return parent


def superset_action(session, exercise, action="toggle"):
    """Apply a superset action to a plan or workout exercise.

    Actions: ``toggle`` (legacy pair toggle/add-next), ``add_next``,
    ``add_previous``, ``leave``. Returns the parent plan/workout.
    """
    action = str(action or "toggle").strip().lower()
    if action not in ("toggle", "add_next", "add_previous", "leave"):
        raise ValidationError("action must be toggle, add_next, add_previous or leave")
    parent = _superset_parent(exercise)
    ordered = _sorted_exercises(parent)
    index = ordered.index(exercise)

    if action == "leave":
        exercise.superset_group = None
        _normalise_superset_groups(parent)
        _touch_superset_parent(parent)
        session.flush()
        return parent

    if action == "add_previous":
        if index == 0:
            raise ValidationError("no previous exercise to superset with")
        other = ordered[index - 1]
        group = other.superset_group or exercise.superset_group or _next_superset_group(ordered)
        other.superset_group = group
        exercise.superset_group = group
    else:
        if index + 1 >= len(ordered):
            if action == "add_next":
                raise ValidationError("no next exercise to superset with")
            return parent
        nxt = ordered[index + 1]
        if (action == "toggle" and exercise.superset_group is not None
                and exercise.superset_group == nxt.superset_group):
            group = exercise.superset_group
            exercise.superset_group = None
            nxt.superset_group = None
            remaining = [e for e in ordered if e.superset_group == group]
            if len(remaining) < 2:
                for item in remaining:
                    item.superset_group = None
        elif exercise.superset_group is not None and nxt.superset_group is None:
            nxt.superset_group = exercise.superset_group
        elif exercise.superset_group is None and nxt.superset_group is not None:
            exercise.superset_group = nxt.superset_group
        else:
            group = exercise.superset_group or nxt.superset_group or _next_superset_group(ordered)
            exercise.superset_group = group
            nxt.superset_group = group
    _normalise_superset_groups(parent)
    _touch_superset_parent(parent)
    session.flush()
    return parent


def move_superset_group(session, exercise, direction):
    """Move an exercise (or its whole superset group) up/down."""
    try:
        direction = int(direction)
    except (TypeError, ValueError):
        raise ValidationError("direction must be an integer")
    if direction == 0:
        return _superset_parent(exercise)
    parent = _superset_parent(exercise)
    ordered = _sorted_exercises(parent)
    group = exercise.superset_group
    if group is None:
        index = ordered.index(exercise)
        target = index + (1 if direction > 0 else -1)
        if 0 <= target < len(ordered):
            ordered[index], ordered[target] = ordered[target], ordered[index]
            _renumber(ordered)
            parent.exercises[:] = ordered
            _touch_superset_parent(parent)
            session.flush()
        return parent

    block = [e for e in ordered if e.superset_group == group]
    if not block:
        return parent
    start = min(ordered.index(item) for item in block)
    end = max(ordered.index(item) for item in block)
    if direction < 0:
        if start == 0:
            return parent
        before = ordered[start - 1]
        new_order = ordered[:start - 1] + block + [before] + ordered[end + 1:]
    else:
        if end >= len(ordered) - 1:
            return parent
        after = ordered[end + 1]
        new_order = ordered[:start] + [after] + block + ordered[end + 2:]
    _renumber(new_order)
    parent.exercises[:] = new_order
    _touch_superset_parent(parent)
    session.flush()
    return parent


# --------------------------------------------------------------------------- #
# plans


def list_plans(session):
    return session.query(Plan).order_by(Plan.name.asc(), Plan.id.asc()).all()


def get_plan(session, plan_id):
    plan = session.get(Plan, plan_id)
    if plan is None:
        raise NotFoundError("plan not found")
    return plan


def create_plan(session, name, notes=""):
    plan = Plan(name=_clean_name(name), notes=_clean_notes(notes))
    session.add(plan)
    session.flush()
    return plan


def update_plan(session, plan_id, name=UNSET, notes=UNSET):
    plan = get_plan(session, plan_id)
    if name is not UNSET:
        plan.name = _clean_name(name)
    if notes is not UNSET:
        plan.notes = _clean_notes(notes)
    plan.updated_at = _now()
    session.flush()
    return plan


def delete_plan(session, plan_id):
    plan = get_plan(session, plan_id)
    for workout in session.query(Workout).filter(Workout.plan_id == plan_id).all():
        workout.plan_id = None
    session.delete(plan)
    session.flush()


def duplicate_plan(session, plan_id):
    plan = get_plan(session, plan_id)
    copy_name = (plan.name + " copy")[:80]
    copy = Plan(name=copy_name, notes=plan.notes)
    session.add(copy)
    session.flush()
    for exercise in _sorted_exercises(plan):
        new_exercise = PlanExercise(
            plan_id=copy.id,
            exercise_id=exercise.exercise_id,
            position=exercise.position,
            rest_seconds=exercise.rest_seconds,
            notes=exercise.notes,
            tracking=exercise.tracking,
            superset_group=exercise.superset_group,
        )
        copy.exercises.append(new_exercise)
        for pset in _sorted_sets(exercise):
            new_exercise.sets.append(PlanSet(
                position=pset.position,
                reps_min=pset.reps_min,
                reps_max=pset.reps_max,
                weight=pset.weight,
                per_side=pset.per_side,
                set_type=pset.set_type,
                rpe=pset.rpe,
            ))
    session.flush()
    return copy


def add_plan_exercise(session, plan_id, exercise_id, catalogue, sets=None,
                      rest_seconds=90, notes="", goal="hypertrophy"):
    plan = get_plan(session, plan_id)
    entry = _entry(catalogue, exercise_id)
    rest = _clean_rest(rest_seconds)
    targets = default_sets(entry, goal) if sets is None else sets
    if not isinstance(targets, list) or not targets:
        raise ValidationError("at least one target set is required")
    cleaned = [_clean_target(item) for item in targets]
    position = len(plan.exercises)
    exercise = PlanExercise(
        plan_id=plan.id,
        exercise_id=exercise_id,
        position=position,
        rest_seconds=rest,
        notes=_clean_notes(notes),
        tracking=_clean_tracking(entry.get("tracking")),
    )
    plan.exercises.append(exercise)
    for index, target in enumerate(cleaned):
        exercise.sets.append(PlanSet(position=index, **target))
    plan.updated_at = _now()
    session.flush()
    return exercise


def update_plan_exercise(session, plan_exercise_id, rest_seconds=UNSET, notes=UNSET,
                         superset_group=UNSET):
    exercise = session.get(PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    if rest_seconds is not UNSET:
        exercise.rest_seconds = _clean_rest(rest_seconds)
    if notes is not UNSET:
        exercise.notes = _clean_notes(notes)
    if superset_group is not UNSET:
        exercise.superset_group = _clean_superset(superset_group)
    exercise.plan.updated_at = _now()
    session.flush()
    return exercise


def remove_plan_exercise(session, plan_exercise_id):
    exercise = session.get(PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    plan = exercise.plan
    plan.exercises.remove(exercise)
    session.delete(exercise)
    _renumber(_sorted_exercises(plan))
    _normalise_superset_groups(plan)
    plan.updated_at = _now()
    session.flush()
    return plan


def reorder_plan_exercises(session, plan_id, ordered_ids):
    plan = get_plan(session, plan_id)
    current = _sorted_exercises(plan)
    try:
        wanted = [int(value) for value in ordered_ids]
    except (TypeError, ValueError):
        raise ValidationError("order must be a list of exercise ids")
    if sorted(wanted) != sorted(e.id for e in current):
        raise ValidationError("order must list every exercise once")
    by_id = {e.id: e for e in current}
    ordered = [by_id[item] for item in wanted]
    _renumber(ordered)
    plan.exercises[:] = ordered
    plan.updated_at = _now()
    session.flush()
    return plan


def move_plan_exercise(session, plan_exercise_id, direction):
    exercise = session.get(PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    plan = exercise.plan
    ordered = _sorted_exercises(plan)
    index = ordered.index(exercise)
    target = index + int(direction)
    if 0 <= target < len(ordered):
        ordered[index], ordered[target] = ordered[target], ordered[index]
        _renumber(ordered)
        plan.exercises[:] = ordered
        plan.updated_at = _now()
        session.flush()
    return plan


def add_plan_set(session, plan_exercise_id, reps_min, reps_max, weight=None,
                 per_side=False, set_type="normal", rpe=None):
    exercise = session.get(PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    target = _clean_target({
        "reps_min": reps_min,
        "reps_max": reps_max,
        "weight": weight,
        "per_side": per_side,
        "set_type": set_type,
        "rpe": rpe,
    })
    position = len(exercise.sets)
    pset = PlanSet(plan_exercise_id=exercise.id, position=position, **target)
    exercise.sets.append(pset)
    exercise.plan.updated_at = _now()
    session.flush()
    return pset


def update_plan_set(session, set_id, reps_min=UNSET, reps_max=UNSET, weight=UNSET,
                    per_side=UNSET, set_type=UNSET, rpe=UNSET):
    pset = session.get(PlanSet, set_id)
    if pset is None:
        raise NotFoundError("plan set not found")
    new_min = pset.reps_min if reps_min is UNSET else _clean_reps(reps_min)
    new_max = pset.reps_max if reps_max is UNSET else _clean_reps(reps_max)
    if new_min is None or new_max is None:
        raise ValidationError("reps are required")
    if new_max < new_min:
        raise ValidationError("reps_max must be greater than or equal to reps_min")
    new_weight = pset.weight if weight is UNSET else _clean_weight(weight)
    new_per_side = pset.per_side if per_side is UNSET else _clean_bool(per_side)
    new_type = pset.set_type if set_type is UNSET else _clean_set_type(set_type)
    new_rpe = pset.rpe if rpe is UNSET else _clean_rpe(rpe)
    if new_rpe is UNSET:
        new_rpe = None
    pset.reps_min = new_min
    pset.reps_max = new_max
    pset.weight = new_weight
    pset.per_side = new_per_side
    pset.set_type = new_type
    pset.rpe = new_rpe
    pset.exercise.plan.updated_at = _now()
    session.flush()
    return pset


def delete_plan_set(session, set_id):
    pset = session.get(PlanSet, set_id)
    if pset is None:
        raise NotFoundError("plan set not found")
    exercise = pset.exercise
    exercise.sets.remove(pset)
    session.delete(pset)
    _renumber(_sorted_sets(exercise))
    exercise.plan.updated_at = _now()
    session.flush()
    return exercise.plan


# --------------------------------------------------------------------------- #
# workouts


def active_workout(session):
    return (session.query(Workout)
            .filter(Workout.finished_at.is_(None))
            .order_by(Workout.started_at.desc(), Workout.id.desc())
            .first())


def get_workout(session, workout_id):
    workout = session.get(Workout, workout_id)
    if workout is None:
        raise NotFoundError("workout not found")
    return workout


def _clean_filter_date(value, name):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    from datetime import date as _date
    if isinstance(value, _date):
        return value
    try:
        return datetime.strptime(str(value).strip()[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("%s must be YYYY-MM-DD" % name)


def _filter_workouts(workouts, query=None, plan_id=None, start_date=None,
                     end_date=None, catalogue=None):
    query_text = str(query or "").strip().lower()
    plan_filter = None
    if plan_id not in (None, ""):
        try:
            plan_filter = int(plan_id)
        except (TypeError, ValueError):
            raise ValidationError("plan_id must be an integer")
    start = _clean_filter_date(start_date, "from")
    end = _clean_filter_date(end_date, "to")
    if start is not None and end is not None and start > end:
        raise ValidationError("from cannot be after to")
    results = []
    for workout in workouts:
        if plan_filter is not None and workout.plan_id != plan_filter:
            continue
        day = workout.started_at.date() if workout.started_at else None
        if start is not None and (day is None or day < start):
            continue
        if end is not None and (day is None or day > end):
            continue
        if query_text:
            haystack = [workout.name or "", workout.notes or ""]
            for exercise in workout.exercises:
                haystack.append(exercise.exercise_id or "")
                haystack.append((exercise.exercise_id or "").replace("_", " "))
                if catalogue is not None:
                    entry = catalogue.get(exercise.exercise_id)
                    if entry:
                        haystack.append(entry.get("name") or "")
            if not any(query_text in item.lower() for item in haystack):
                continue
        results.append(workout)
    return results


def list_workouts(session, query=None, plan_id=None, start_date=None,
                  end_date=None, catalogue=None):
    workouts = (session.query(Workout)
                .order_by(Workout.started_at.desc(), Workout.id.desc())
                .all())
    return _filter_workouts(workouts, query=query, plan_id=plan_id,
                            start_date=start_date, end_date=end_date,
                            catalogue=catalogue)


def finished_workouts(session, query=None, plan_id=None, start_date=None,
                      end_date=None, catalogue=None):
    workouts = (session.query(Workout)
                .filter(Workout.finished_at.is_not(None))
                .order_by(Workout.started_at.desc(), Workout.id.desc())
                .all())
    return _filter_workouts(workouts, query=query, plan_id=plan_id,
                            start_date=start_date, end_date=end_date,
                            catalogue=catalogue)


def plans_containing_exercise(session, exercise_id):
    return [plan for plan in list_plans(session)
            if any(ex.exercise_id == exercise_id for ex in plan.exercises)]


def _new_workout_set(target, position):
    return WorkoutSet(
        position=position,
        weight=target.get("weight"),
        reps=None,
        target_reps_min=target.get("reps_min"),
        target_reps_max=target.get("reps_max"),
        per_side=bool(target.get("per_side", False)),
        completed=False,
        rpe=None,
        set_type=target.get("set_type", "normal"),
    )


def start_workout(session, catalogue, plan_id=None, name=None, client_id=None,
                  program_day_id=None):
    client = str(client_id).strip() if client_id else None
    if client:
        existing = session.query(Workout).filter(Workout.client_id == client).first()
        if existing is not None:
            return existing
    program_day = None
    if program_day_id not in (None, ""):
        try:
            program_day_id = int(program_day_id)
        except (TypeError, ValueError):
            raise ValidationError("program_day_id must be an integer")
        program_day = session.get(ProgramDay, program_day_id)
        if program_day is None:
            raise ValidationError("unknown program_day: %s" % program_day_id)
        if plan_id is None and program_day.plan_id is not None:
            plan_id = program_day.plan_id
    active = active_workout(session)
    if active is not None:
        raise ConflictError("an active workout already exists", active_id=active.id)
    if plan_id is not None:
        plan = get_plan(session, plan_id)
        workout = Workout(
            plan_id=plan.id,
            name=_clean_name(plan.name if name is None else name),
            started_at=_now(),
            client_id=client,
            program_day_id=program_day.id if program_day is not None else None,
        )
        session.add(workout)
        session.flush()
        for index, exercise in enumerate(_sorted_exercises(plan)):
            new_exercise = WorkoutExercise(
                workout_id=workout.id,
                exercise_id=exercise.exercise_id,
                position=index,
                rest_seconds=exercise.rest_seconds,
                notes=exercise.notes,
                tracking=exercise.tracking,
                superset_group=exercise.superset_group,
            )
            workout.exercises.append(new_exercise)
            for set_index, pset in enumerate(_sorted_sets(exercise)):
                new_exercise.sets.append(_new_workout_set({
                    "reps_min": pset.reps_min,
                    "reps_max": pset.reps_max,
                    "weight": pset.weight,
                    "per_side": pset.per_side,
                    "set_type": pset.set_type,
                }, set_index))
    else:
        workout = Workout(
            plan_id=None,
            name=_clean_name("Workout" if name is None else name),
            started_at=_now(),
            client_id=client,
            program_day_id=program_day.id if program_day is not None else None,
        )
        session.add(workout)
    session.flush()
    return workout


def update_workout(session, workout_id, name=UNSET, notes=UNSET, started_at=UNSET,
                   finished_at=UNSET):
    workout = get_workout(session, workout_id)
    if name is not UNSET:
        workout.name = _clean_name(name)
    if notes is not UNSET:
        workout.notes = _clean_notes(notes)
    if started_at is not UNSET:
        cleaned = _clean_datetime(started_at)
        if cleaned is not None:
            workout.started_at = cleaned
    if finished_at is not UNSET:
        workout.finished_at = _clean_datetime(finished_at)
    if (workout.finished_at is not None and workout.started_at is not None
            and workout.finished_at < workout.started_at):
        raise ValidationError("finished_at cannot be before started_at")
    session.flush()
    return workout


def finish_workout(session, workout_id):
    workout = get_workout(session, workout_id)
    if workout.finished_at is not None:
        raise ConflictError("workout is already finished")
    workout.finished_at = _now()
    session.flush()
    return workout


def delete_workout(session, workout_id):
    workout = get_workout(session, workout_id)
    session.delete(workout)
    session.flush()


def add_workout_exercise(session, workout_id, exercise_id, catalogue, sets=None,
                         rest_seconds=90, notes="", goal="hypertrophy"):
    workout = get_workout(session, workout_id)
    entry = _entry(catalogue, exercise_id)
    rest = _clean_rest(rest_seconds)
    targets = default_sets(entry, goal) if sets is None else sets
    if not isinstance(targets, list) or not targets:
        raise ValidationError("at least one target set is required")
    cleaned = [_clean_target(item) for item in targets]
    position = len(workout.exercises)
    exercise = WorkoutExercise(
        workout_id=workout.id,
        exercise_id=exercise_id,
        position=position,
        rest_seconds=rest,
        notes=_clean_notes(notes),
        tracking=_clean_tracking(entry.get("tracking")),
    )
    workout.exercises.append(exercise)
    for index, target in enumerate(cleaned):
        exercise.sets.append(_new_workout_set(target, index))
    session.flush()
    return exercise


def update_workout_exercise(session, workout_exercise_id, rest_seconds=UNSET,
                            notes=UNSET, superset_group=UNSET):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    if rest_seconds is not UNSET:
        exercise.rest_seconds = _clean_rest(rest_seconds)
    if notes is not UNSET:
        exercise.notes = _clean_notes(notes)
    if superset_group is not UNSET:
        exercise.superset_group = _clean_superset(superset_group)
    session.flush()
    return exercise


def remove_workout_exercise(session, workout_exercise_id):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    workout = exercise.workout
    workout.exercises.remove(exercise)
    session.delete(exercise)
    _renumber(_sorted_exercises(workout))
    _normalise_superset_groups(workout)
    session.flush()
    return workout


def reorder_workout_exercises(session, workout_id, ordered_ids):
    workout = get_workout(session, workout_id)
    current = _sorted_exercises(workout)
    try:
        wanted = [int(value) for value in ordered_ids]
    except (TypeError, ValueError):
        raise ValidationError("order must be a list of exercise ids")
    if sorted(wanted) != sorted(e.id for e in current):
        raise ValidationError("order must list every exercise once")
    by_id = {e.id: e for e in current}
    ordered = [by_id[item] for item in wanted]
    _renumber(ordered)
    workout.exercises[:] = ordered
    session.flush()
    return workout


def move_workout_exercise(session, workout_exercise_id, direction):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    workout = exercise.workout
    ordered = _sorted_exercises(workout)
    index = ordered.index(exercise)
    target = index + int(direction)
    if 0 <= target < len(ordered):
        ordered[index], ordered[target] = ordered[target], ordered[index]
        _renumber(ordered)
        workout.exercises[:] = ordered
        session.flush()
    return workout


def _check_completed(tracking, completed, reps, duration_seconds, distance_m):
    if not completed:
        return
    if duration_seconds is not None or reps is not None or distance_m is not None:
        pass
    if tracking == "duration":
        if duration_seconds is None:
            raise ValidationError("duration_seconds is required before completing a set")
    elif tracking == "distance":
        if distance_m is None:
            raise ValidationError("distance_m is required before completing a set")
    elif reps is None:
        raise ValidationError("reps are required before completing a set")


def add_workout_set(session, workout_exercise_id, weight=None, reps=None,
                    completed=False, rpe=None, duration_seconds=None, distance_m=None,
                    set_type="normal", client_id=None):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    client = str(client_id).strip() if client_id else None
    if client:
        existing = session.query(WorkoutSet).filter(WorkoutSet.client_id == client).first()
        if existing is not None:
            return existing
    new_weight = _clean_weight(weight)
    new_reps = _clean_reps(reps)
    new_rpe = _clean_rpe(rpe)
    new_duration = _clean_duration(duration_seconds)
    new_distance = _clean_distance(distance_m)
    new_completed = _clean_bool(completed)
    new_type = _clean_set_type(set_type)
    _check_completed(exercise.tracking, new_completed, new_reps, new_duration, new_distance)
    if (new_weight is None and new_reps is None and new_duration is None
            and new_distance is None and not new_completed):
        previous = _sorted_sets(exercise)
        if previous:
            last = previous[-1]
            new_weight = last.weight
            new_reps = last.reps
            new_duration = last.duration_seconds
            new_distance = last.distance_m
    position = len(exercise.sets)
    wset = WorkoutSet(
        workout_exercise_id=exercise.id,
        position=position,
        weight=new_weight,
        reps=new_reps,
        duration_seconds=new_duration,
        distance_m=new_distance,
        completed=new_completed,
        rpe=new_rpe,
        set_type=new_type,
        client_id=client,
    )
    exercise.sets.append(wset)
    session.flush()
    return wset


def update_workout_set(session, set_id, weight=UNSET, reps=UNSET, completed=UNSET,
                       rpe=UNSET, duration_seconds=UNSET, distance_m=UNSET,
                       set_type=UNSET):
    wset = session.get(WorkoutSet, set_id)
    if wset is None:
        raise NotFoundError("workout set not found")
    exercise = wset.exercise
    new_weight = wset.weight if weight is UNSET else _clean_weight(weight)
    new_reps = wset.reps if reps is UNSET else _clean_reps(reps)
    new_rpe = wset.rpe if rpe is UNSET else _clean_rpe(rpe)
    new_duration = (wset.duration_seconds if duration_seconds is UNSET
                    else _clean_duration(duration_seconds))
    new_distance = (wset.distance_m if distance_m is UNSET
                    else _clean_distance(distance_m))
    new_completed = wset.completed if completed is UNSET else _clean_bool(completed)
    new_type = wset.set_type if set_type is UNSET else _clean_set_type(set_type)
    if new_rpe is UNSET:
        new_rpe = None
    _check_completed(exercise.tracking, new_completed, new_reps, new_duration, new_distance)
    wset.weight = new_weight
    wset.reps = new_reps
    wset.rpe = new_rpe
    wset.duration_seconds = new_duration
    wset.distance_m = new_distance
    wset.completed = new_completed
    wset.set_type = new_type
    session.flush()
    return wset


def delete_workout_set(session, set_id):
    wset = session.get(WorkoutSet, set_id)
    if wset is None:
        raise NotFoundError("workout set not found")
    exercise = wset.exercise
    workout = exercise.workout
    exercise.sets.remove(wset)
    session.delete(wset)
    _renumber(_sorted_sets(exercise))
    session.flush()
    return workout


# --------------------------------------------------------------------------- #
# stats, history and personal records


def _completed_sets(workout):
    results = []
    for exercise in _sorted_exercises(workout):
        for wset in _sorted_sets(exercise):
            if wset.completed and wset.set_type != "warmup":
                results.append(wset)
    return results


def workout_stats(workout):
    completed = _completed_sets(workout)
    volume = sum((wset.weight or 0) * (wset.reps or 0) for wset in completed)
    duration = None
    if workout.finished_at is not None and workout.started_at is not None:
        duration = max(0, int((workout.finished_at - workout.started_at).total_seconds()))
    return {
        "exercises": len(workout.exercises),
        "sets": len(completed),
        "volume": volume,
        "duration_seconds": duration,
    }


def _completed_exercise_rows(session, exercise_id, exclude_workout_id=None):
    query = (session.query(WorkoutSet)
             .join(WorkoutExercise,
                   WorkoutSet.workout_exercise_id == WorkoutExercise.id)
             .join(Workout, WorkoutExercise.workout_id == Workout.id)
             .filter(WorkoutExercise.exercise_id == exercise_id)
             .filter(WorkoutSet.completed.is_(True))
             .filter(WorkoutSet.set_type != "warmup")
             .filter(Workout.finished_at.is_not(None)))
    if exclude_workout_id is not None:
        query = query.filter(Workout.id != exclude_workout_id)
    return (query
            .order_by(Workout.started_at.desc(), Workout.id.desc(),
                      WorkoutExercise.position.asc(), WorkoutSet.position.asc())
            .all())


def _set_payload(wset):
    return {
        "weight": wset.weight,
        "reps": wset.reps,
        "rpe": wset.rpe,
        "per_side": bool(wset.per_side),
        "duration_seconds": wset.duration_seconds,
        "distance_m": wset.distance_m,
        "set_type": wset.set_type,
    }


def last_performance(session, exercise_id, exclude_workout_id=None):
    rows = _completed_exercise_rows(session, exercise_id, exclude_workout_id)
    if not rows:
        return None
    first_workout = rows[0].exercise.workout
    return {
        "workout_id": first_workout.id,
        "workout_name": first_workout.name,
        "started_at": _iso(first_workout.started_at),
        "sets": [_set_payload(wset) for wset in rows
                 if wset.exercise.workout.id == first_workout.id],
    }


def exercise_history(session, exercise_id, limit=5):
    rows = _completed_exercise_rows(session, exercise_id)
    sessions_by_id = {}
    order = []
    for wset in rows:
        workout = wset.exercise.workout
        if workout.id not in sessions_by_id:
            sessions_by_id[workout.id] = {
                "workout_id": workout.id,
                "workout_name": workout.name,
                "started_at": _iso(workout.started_at),
                "sets": [],
            }
            order.append(workout.id)
        sessions_by_id[workout.id]["sets"].append(_set_payload(wset))

    weights = [wset.weight for wset in rows if wset.weight is not None]
    reps = [wset.reps for wset in rows if wset.reps is not None]
    one_rms = [wset.weight * (1 + wset.reps / 30.0)
               for wset in rows
               if wset.weight is not None and wset.weight > 0 and wset.reps]
    durations = [wset.duration_seconds for wset in rows
                 if wset.duration_seconds is not None]
    distances = [wset.distance_m for wset in rows if wset.distance_m is not None]
    set_volumes = [float(wset.weight) * int(wset.reps) for wset in rows
                   if wset.weight is not None and wset.reps is not None]
    last_performed = rows[0].exercise.workout.started_at if rows else None
    sessions = [sessions_by_id[wid] for wid in order[:limit if limit else None]]
    return {
        "exercise_id": exercise_id,
        "sessions": sessions,
        "prs": {
            "heaviest_weight": max(weights) if weights else None,
            "best_reps": max(reps) if reps else None,
            "best_1rm": round(max(one_rms), 1) if one_rms else None,
            "best_set_volume": round(max(set_volumes), 1) if set_volumes else None,
            "best_duration_seconds": max(durations) if durations else None,
            "best_distance_m": max(distances) if distances else None,
            "last_performed": _iso(last_performed),
        },
    }


# --------------------------------------------------------------------------- #
# serialization


def _catalogue_info(catalogue, exercise_id):
    entry = catalogue.get(exercise_id) if catalogue is not None else None
    if not entry:
        return {"name": exercise_id.replace("_", " ").title(), "media": None}
    media = entry.get("media") or []
    return {
        "name": entry.get("name"),
        "media": media[0].get("url") if media else None,
    }


def plan_to_dict(plan, catalogue=None):
    exercises = []
    for exercise in _sorted_exercises(plan):
        info = _catalogue_info(catalogue, exercise.exercise_id)
        exercises.append({
            "id": exercise.id,
            "exercise_id": exercise.exercise_id,
            "name": info["name"],
            "media": info["media"],
            "position": exercise.position,
            "rest_seconds": exercise.rest_seconds,
            "notes": exercise.notes,
            "tracking": exercise.tracking,
            "superset_group": exercise.superset_group,
            "sets": [{
                "id": pset.id,
                "position": pset.position,
                "reps_min": pset.reps_min,
                "reps_max": pset.reps_max,
                "weight": pset.weight,
                "per_side": bool(pset.per_side),
                "set_type": pset.set_type,
                "rpe": pset.rpe,
            } for pset in _sorted_sets(exercise)],
        })
    labels = _superset_labels(_sorted_exercises(plan))
    for index, exercise in enumerate(exercises):
        exercise["superset_label"] = labels.get(index)
    return {
        "id": plan.id,
        "name": plan.name,
        "notes": plan.notes,
        "created_at": _iso(plan.created_at),
        "updated_at": _iso(plan.updated_at),
        "exercises": exercises,
    }


def workout_to_dict(workout, catalogue=None):
    exercises = []
    for exercise in _sorted_exercises(workout):
        info = _catalogue_info(catalogue, exercise.exercise_id)
        exercises.append({
            "id": exercise.id,
            "exercise_id": exercise.exercise_id,
            "name": info["name"],
            "media": info["media"],
            "position": exercise.position,
            "rest_seconds": exercise.rest_seconds,
            "notes": exercise.notes,
            "tracking": exercise.tracking,
            "superset_group": exercise.superset_group,
            "sets": [{
                "id": wset.id,
                "position": wset.position,
                "weight": wset.weight,
                "reps": wset.reps,
                "duration_seconds": wset.duration_seconds,
                "distance_m": wset.distance_m,
                "target_reps_min": wset.target_reps_min,
                "target_reps_max": wset.target_reps_max,
                "per_side": bool(wset.per_side),
                "completed": bool(wset.completed),
                "rpe": wset.rpe,
                "set_type": wset.set_type,
            } for wset in _sorted_sets(exercise)],
        })
    labels = _superset_labels(_sorted_exercises(workout))
    for index, exercise in enumerate(exercises):
        exercise["superset_label"] = labels.get(index)
    return {
        "id": workout.id,
        "plan_id": workout.plan_id,
        "name": workout.name,
        "notes": workout.notes,
        "started_at": _iso(workout.started_at),
        "finished_at": _iso(workout.finished_at),
        "program_day_id": workout.program_day_id,
        "active": workout.finished_at is None,
        "stats": workout_stats(workout),
        "exercises": exercises,
    }



# --------------------------------------------------------------------------- #
# phase 1 extras: duplicate/move sets, replace, repeat, save as plan


def duplicate_plan_exercise(session, plan_exercise_id):
    exercise = session.get(PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    plan = exercise.plan
    ordered = _sorted_exercises(plan)
    index = ordered.index(exercise)
    group = (_next_superset_group(ordered)
             if exercise.superset_group is not None else None)
    duplicate = PlanExercise(
        plan_id=plan.id,
        exercise_id=exercise.exercise_id,
        position=exercise.position,
        rest_seconds=exercise.rest_seconds,
        notes=exercise.notes,
        tracking=exercise.tracking,
        superset_group=group,
    )
    for set_index, pset in enumerate(_sorted_sets(exercise)):
        duplicate.sets.append(PlanSet(
            position=set_index,
            reps_min=pset.reps_min,
            reps_max=pset.reps_max,
            weight=pset.weight,
            per_side=pset.per_side,
            set_type=pset.set_type,
            rpe=pset.rpe,
        ))
    plan.exercises.append(duplicate)
    ordered.insert(index + 1, duplicate)
    _renumber(ordered)
    plan.exercises[:] = ordered
    plan.updated_at = _now()
    session.flush()
    return duplicate


def duplicate_workout_exercise(session, workout_exercise_id):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    workout = exercise.workout
    ordered = _sorted_exercises(workout)
    index = ordered.index(exercise)
    group = (_next_superset_group(ordered)
             if exercise.superset_group is not None else None)
    duplicate = WorkoutExercise(
        workout_id=workout.id,
        exercise_id=exercise.exercise_id,
        position=exercise.position,
        rest_seconds=exercise.rest_seconds,
        notes=exercise.notes,
        tracking=exercise.tracking,
        superset_group=group,
    )
    for set_index, wset in enumerate(_sorted_sets(exercise)):
        duplicate.sets.append(WorkoutSet(
            position=set_index,
            weight=wset.weight,
            reps=None,
            duration_seconds=None,
            distance_m=None,
            target_reps_min=wset.target_reps_min,
            target_reps_max=wset.target_reps_max,
            per_side=wset.per_side,
            completed=False,
            rpe=None,
            set_type=wset.set_type,
        ))
    workout.exercises.append(duplicate)
    ordered.insert(index + 1, duplicate)
    _renumber(ordered)
    workout.exercises[:] = ordered
    session.flush()
    return duplicate


def copy_plan_set(session, set_id, target_plan_exercise_id):
    pset = session.get(PlanSet, set_id)
    if pset is None:
        raise NotFoundError("plan set not found")
    target = session.get(PlanExercise, target_plan_exercise_id)
    if target is None:
        raise NotFoundError("target plan exercise not found")
    if target.plan_id != pset.exercise.plan_id:
        raise ValidationError("target exercise must be in the same plan")
    copy = PlanSet(
        plan_exercise_id=target.id,
        position=len(target.sets),
        reps_min=pset.reps_min,
        reps_max=pset.reps_max,
        weight=pset.weight,
        per_side=pset.per_side,
        set_type=pset.set_type,
        rpe=pset.rpe,
    )
    target.sets.append(copy)
    _renumber(_sorted_sets(target))
    target.plan.updated_at = _now()
    session.flush()
    return copy


def copy_workout_set(session, set_id, target_workout_exercise_id):
    wset = session.get(WorkoutSet, set_id)
    if wset is None:
        raise NotFoundError("workout set not found")
    target = session.get(WorkoutExercise, target_workout_exercise_id)
    if target is None:
        raise NotFoundError("target workout exercise not found")
    if target.workout_id != wset.exercise.workout_id:
        raise ValidationError("target exercise must be in the same workout")
    tracking = target.tracking
    copy = WorkoutSet(
        workout_exercise_id=target.id,
        position=len(target.sets),
        weight=wset.weight,
        reps=wset.reps if tracking in ("weight_reps", "reps") else None,
        duration_seconds=wset.duration_seconds if tracking == "duration" else None,
        distance_m=wset.distance_m if tracking == "distance" else None,
        target_reps_min=wset.target_reps_min,
        target_reps_max=wset.target_reps_max,
        per_side=wset.per_side,
        completed=False,
        rpe=wset.rpe,
        set_type=wset.set_type,
    )
    target.sets.append(copy)
    _renumber(_sorted_sets(target))
    session.flush()
    return copy


def duplicate_workout_set(session, set_id):
    wset = session.get(WorkoutSet, set_id)
    if wset is None:
        raise NotFoundError("workout set not found")
    exercise = wset.exercise
    ordered = _sorted_sets(exercise)
    index = ordered.index(wset)
    duplicate = WorkoutSet(
        workout_exercise_id=exercise.id,
        weight=wset.weight,
        reps=wset.reps,
        duration_seconds=wset.duration_seconds,
        distance_m=wset.distance_m,
        target_reps_min=wset.target_reps_min,
        target_reps_max=wset.target_reps_max,
        per_side=wset.per_side,
        completed=False,
        rpe=wset.rpe,
        set_type=wset.set_type,
    )
    exercise.sets.append(duplicate)
    ordered.insert(index + 1, duplicate)
    _renumber(ordered)
    session.flush()
    return duplicate


def move_workout_set(session, set_id, direction):
    wset = session.get(WorkoutSet, set_id)
    if wset is None:
        raise NotFoundError("workout set not found")
    exercise = wset.exercise
    ordered = _sorted_sets(exercise)
    index = ordered.index(wset)
    target = index + int(direction)
    if 0 <= target < len(ordered):
        ordered[index], ordered[target] = ordered[target], ordered[index]
        _renumber(ordered)
        exercise.sets[:] = ordered
        session.flush()
    return wset


def duplicate_plan_set(session, set_id):
    pset = session.get(PlanSet, set_id)
    if pset is None:
        raise NotFoundError("plan set not found")
    exercise = pset.exercise
    ordered = _sorted_sets(exercise)
    index = ordered.index(pset)
    duplicate = PlanSet(
        plan_exercise_id=exercise.id,
        reps_min=pset.reps_min,
        reps_max=pset.reps_max,
        weight=pset.weight,
        per_side=pset.per_side,
        set_type=pset.set_type,
        rpe=pset.rpe,
    )
    exercise.sets.append(duplicate)
    ordered.insert(index + 1, duplicate)
    _renumber(ordered)
    exercise.plan.updated_at = _now()
    session.flush()
    return duplicate


def move_plan_set(session, set_id, direction):
    pset = session.get(PlanSet, set_id)
    if pset is None:
        raise NotFoundError("plan set not found")
    exercise = pset.exercise
    ordered = _sorted_sets(exercise)
    index = ordered.index(pset)
    target = index + int(direction)
    if 0 <= target < len(ordered):
        ordered[index], ordered[target] = ordered[target], ordered[index]
        _renumber(ordered)
        exercise.sets[:] = ordered
        exercise.plan.updated_at = _now()
        session.flush()
    return pset


def replace_workout_exercise(session, workout_exercise_id, exercise_id, catalogue):
    exercise = session.get(WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    entry = _entry(catalogue, exercise_id)
    exercise.exercise_id = exercise_id
    exercise.tracking = _clean_tracking(entry.get("tracking"))
    session.flush()
    return exercise


def repeat_workout(session, catalogue, workout_id):
    source = get_workout(session, workout_id)
    active = active_workout(session)
    if active is not None:
        raise ConflictError("an active workout already exists", active_id=active.id)
    workout = Workout(
        plan_id=source.plan_id,
        name=source.name,
        started_at=_now(),
        notes=source.notes,
    )
    session.add(workout)
    session.flush()
    for index, exercise in enumerate(_sorted_exercises(source)):
        new_exercise = WorkoutExercise(
            workout_id=workout.id,
            exercise_id=exercise.exercise_id,
            position=index,
            rest_seconds=exercise.rest_seconds,
            notes=exercise.notes,
            tracking=exercise.tracking,
            superset_group=exercise.superset_group,
        )
        workout.exercises.append(new_exercise)
        for set_index, wset in enumerate(_sorted_sets(exercise)):
            new_exercise.sets.append(WorkoutSet(
                position=set_index,
                weight=wset.weight,
                reps=None,
                duration_seconds=None,
                distance_m=None,
                target_reps_min=wset.target_reps_min,
                target_reps_max=wset.target_reps_max,
                per_side=wset.per_side,
                completed=False,
                rpe=None,
                set_type=wset.set_type,
            ))
    session.flush()
    return workout


def save_workout_as_plan(session, workout_id, name=None, catalogue=None):
    workout = get_workout(session, workout_id)
    plan = create_plan(session, name if name is not None else workout.name, notes="")
    for index, exercise in enumerate(_sorted_exercises(workout)):
        info = _catalogue_info(catalogue, exercise.exercise_id)
        new_exercise = PlanExercise(
            plan_id=plan.id,
            exercise_id=exercise.exercise_id,
            position=index,
            rest_seconds=exercise.rest_seconds,
            notes=exercise.notes,
            tracking=exercise.tracking,
            superset_group=exercise.superset_group,
        )
        plan.exercises.append(new_exercise)
        for set_index, wset in enumerate(_sorted_sets(exercise)):
            if wset.reps is not None:
                reps_min = wset.reps
                reps_max = wset.reps
            else:
                reps_min = wset.target_reps_min if wset.target_reps_min is not None else 8
                reps_max = wset.target_reps_max if wset.target_reps_max is not None else 12
            if reps_max < reps_min:
                reps_max = reps_min
            new_exercise.sets.append(PlanSet(
                position=set_index,
                reps_min=reps_min,
                reps_max=reps_max,
                weight=wset.weight,
                per_side=wset.per_side,
                set_type=wset.set_type,
            ))
    session.flush()
    return plan
