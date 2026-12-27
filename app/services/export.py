"""Backup export/import (JSON) and workouts CSV export."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from ..models import (
    CustomExercise,
    ExerciseFavorite,
    Measurement,
    Plan,
    PlanExercise,
    PlanSet,
    Program,
    ProgramDay,
    Setting,
    Workout,
    WorkoutExercise,
    WorkoutSet,
)
from . import library, measurements, settings as settings_service, training
from .training import ValidationError

EXPORT_VERSION = 1


def _iso(dt):
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def export_data(session):
    catalogue = None
    plans = training.list_plans(session)
    plan_index = {plan.id: index for index, plan in enumerate(plans)}
    payload = {
        "version": EXPORT_VERSION,
        "exported_at": _iso(datetime.now(timezone.utc).replace(tzinfo=None)),
        "settings": settings_service.get_settings(session),
        "plans": [
            {
                "name": plan.name,
                "notes": plan.notes,
                "exercises": [
                    {
                        "exercise_id": exercise.exercise_id,
                        "position": exercise.position,
                        "rest_seconds": exercise.rest_seconds,
                        "notes": exercise.notes,
                        "tracking": exercise.tracking,
                        "superset_group": exercise.superset_group,
                        "sets": [
                            {
                                "position": pset.position,
                                "reps_min": pset.reps_min,
                                "reps_max": pset.reps_max,
                                "weight": pset.weight,
                                "per_side": bool(pset.per_side),
                                "set_type": pset.set_type,
                                "rpe": pset.rpe,
                            }
                            for pset in training._sorted_sets(exercise)
                        ],
                    }
                    for exercise in training._sorted_exercises(plan)
                ],
            }
            for plan in plans
        ],
        "workouts": [
            {
                "name": workout.name,
                "notes": workout.notes,
                "plan_index": plan_index.get(workout.plan_id),
                "started_at": _iso(workout.started_at),
                "finished_at": _iso(workout.finished_at),
                "client_id": workout.client_id,
                "exercises": [
                    {
                        "exercise_id": exercise.exercise_id,
                        "position": exercise.position,
                        "rest_seconds": exercise.rest_seconds,
                        "notes": exercise.notes,
                        "tracking": exercise.tracking,
                        "superset_group": exercise.superset_group,
                        "sets": [
                            {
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
                            }
                            for wset in training._sorted_sets(exercise)
                        ],
                    }
                    for exercise in training._sorted_exercises(workout)
                ],
            }
            for workout in training.list_workouts(session)
        ],
        "measurements": [
            measurements.measurement_to_dict(row)
            for row in sorted(measurements.list_measurements(session),
                              key=lambda r: (r.date, r.id))
        ],
        "custom_exercises": [
            library.custom_to_dict(row)
            for row in library.list_custom_exercises(session, include_archived=True)
        ],
        "favorites": library.list_favorites(session),
        "programs": [
            {
                "name": program.name,
                "notes": program.notes,
                "goal": program.goal,
                "weeks": program.weeks,
                "days_per_week": program.days_per_week,
                "start_date": program.start_date.isoformat() if program.start_date else None,
                "days": [
                    {
                        "week_index": day.week_index,
                        "day_index": day.day_index,
                        "title": day.title,
                        "plan_index": plan_index.get(day.plan_id),
                    }
                    for day in program.days
                ],
            }
            for program in session.query(Program).order_by(Program.id).all()
        ],
    }
    return payload


def _require_list(payload, key):
    value = payload.get(key, [])
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("%s must be a list" % key)
    return value


def _parse_dt(value):
    if value in (None, ""):
        return None
    text = str(value)
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValidationError("invalid datetime: %s" % value)
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _parse_date(value):
    if value in (None, ""):
        return None
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def _clear_all(session):
    for model in (ProgramDay, Program, WorkoutSet, WorkoutExercise, Workout,
                  PlanSet, PlanExercise, Plan, Measurement, ExerciseFavorite,
                  CustomExercise, Setting):
        session.query(model).delete()
    session.flush()


def import_data(session, payload, mode="merge", catalogue=None):
    if mode not in ("merge", "replace"):
        raise ValidationError("mode must be merge or replace")
    if not isinstance(payload, dict):
        raise ValidationError("backup must be a JSON object")
    for key in ("plans", "workouts", "measurements", "custom_exercises",
                "favorites", "programs"):
        _require_list(payload, key)
    if "settings" in payload and not isinstance(payload.get("settings"), dict):
        raise ValidationError("settings must be an object")

    if mode == "replace":
        _clear_all(session)

    imported_plans = []
    for plan_data in _require_list(payload, "plans"):
        if not isinstance(plan_data, dict):
            raise ValidationError("each plan must be an object")
        plan = training.create_plan(session, plan_data.get("name"),
                                    plan_data.get("notes", ""))
        imported_plans.append(plan)
        for exercise_data in plan_data.get("exercises", []) or []:
            if not isinstance(exercise_data, dict):
                raise ValidationError("each plan exercise must be an object")
            exercise = PlanExercise(
                plan_id=plan.id,
                exercise_id=str(exercise_data.get("exercise_id") or ""),
                position=int(exercise_data.get("position", 0) or 0),
                rest_seconds=training._clean_rest(exercise_data.get("rest_seconds", 90)),
                notes=str(exercise_data.get("notes", "") or ""),
                tracking=training._clean_tracking(exercise_data.get("tracking")),
                superset_group=training._clean_superset(exercise_data.get("superset_group")),
            )
            if not exercise.exercise_id:
                raise ValidationError("plan exercise needs exercise_id")
            plan.exercises.append(exercise)
            for set_index, set_data in enumerate(exercise_data.get("sets", []) or []):
                if not isinstance(set_data, dict):
                    raise ValidationError("each plan set must be an object")
                cleaned = training._clean_target(set_data)
                exercise.sets.append(PlanSet(position=set_index, **cleaned))
    session.flush()

    imported_custom = []
    for custom_data in _require_list(payload, "custom_exercises"):
        if not isinstance(custom_data, dict):
            raise ValidationError("each custom exercise must be an object")
        row = library.create_custom_exercise(
            session,
            custom_data.get("name"),
            pattern=custom_data.get("pattern", "accessory"),
            primary_muscles=custom_data.get("primaryMuscles") or ["chest"],
            secondary_muscles=custom_data.get("secondaryMuscles") or [],
            equipment=custom_data.get("equipment") or [],
            tracking=custom_data.get("tracking", "weight_reps"),
            level=custom_data.get("level", "beginner"),
            mechanics=custom_data.get("mechanics", "compound"),
            instructions=custom_data.get("instructions") or [],
            notes=custom_data.get("notes", ""),
            archived=custom_data.get("archived", False),
        )
        imported_custom.append(row)

    for exercise_id in _require_list(payload, "favorites"):
        if not isinstance(exercise_id, str):
            raise ValidationError("favorites must be exercise id strings")
        library.set_favorite(session, exercise_id, True)

    for workout_data in _require_list(payload, "workouts"):
        if not isinstance(workout_data, dict):
            raise ValidationError("each workout must be an object")
        plan_index = workout_data.get("plan_index")
        plan_id = None
        if plan_index is not None:
            try:
                plan_id = imported_plans[int(plan_index)].id
            except (IndexError, ValueError, TypeError):
                plan_id = None
        workout = Workout(
            plan_id=plan_id,
            name=training._clean_name(workout_data.get("name", "Workout")),
            notes=str(workout_data.get("notes", "") or ""),
            started_at=_parse_dt(workout_data.get("started_at")) or training._now(),
            finished_at=_parse_dt(workout_data.get("finished_at")),
            client_id=workout_data.get("client_id"),
        )
        session.add(workout)
        session.flush()
        for exercise_data in workout_data.get("exercises", []) or []:
            if not isinstance(exercise_data, dict):
                raise ValidationError("each workout exercise must be an object")
            exercise = WorkoutExercise(
                workout_id=workout.id,
                exercise_id=str(exercise_data.get("exercise_id") or ""),
                position=int(exercise_data.get("position", 0) or 0),
                rest_seconds=training._clean_rest(exercise_data.get("rest_seconds", 90)),
                notes=str(exercise_data.get("notes", "") or ""),
                tracking=training._clean_tracking(exercise_data.get("tracking")),
                superset_group=training._clean_superset(exercise_data.get("superset_group")),
            )
            if not exercise.exercise_id:
                raise ValidationError("workout exercise needs exercise_id")
            workout.exercises.append(exercise)
            for set_index, set_data in enumerate(exercise_data.get("sets", []) or []):
                if not isinstance(set_data, dict):
                    raise ValidationError("each workout set must be an object")
                exercise.sets.append(WorkoutSet(
                    position=set_index,
                    weight=training._clean_weight(set_data.get("weight")),
                    reps=training._clean_reps(set_data.get("reps")),
                    duration_seconds=training._clean_duration(set_data.get("duration_seconds")),
                    distance_m=training._clean_distance(set_data.get("distance_m")),
                    target_reps_min=set_data.get("target_reps_min"),
                    target_reps_max=set_data.get("target_reps_max"),
                    per_side=bool(set_data.get("per_side", False)),
                    completed=bool(set_data.get("completed", False)),
                    rpe=training._clean_rpe(set_data.get("rpe"))
                    if set_data.get("rpe") not in (None, "") else None,
                    set_type=training._clean_set_type(set_data.get("set_type")),
                ))
    session.flush()

    for item in _require_list(payload, "measurements"):
        if not isinstance(item, dict):
            raise ValidationError("each measurement must be an object")
        measurements.create_measurement(session, item.get("date"), **{
            key: item.get(key) for key in
            ("weight_kg", "body_fat_pct", "neck", "shoulders", "chest", "waist",
             "hips", "biceps_l", "biceps_r", "forearms_l", "forearms_r",
             "thighs_l", "thighs_r", "calves_l", "calves_r", "note")
        })

    if isinstance(payload.get("settings"), dict):
        changes = {key: value for key, value in payload["settings"].items()
                   if key in settings_service.DEFAULT_SETTINGS and value is not None}
        known = {}
        for key, value in changes.items():
            try:
                known[key] = settings_service.clean_setting(key, value)
            except settings_service.SettingsError as error:
                raise ValidationError(str(error))
        if known:
            settings_service.update_settings(session, **known)

    for program_data in _require_list(payload, "programs"):
        if not isinstance(program_data, dict):
            raise ValidationError("each program must be an object")
        from . import programs as programs_service

        program = programs_service.create_program(
            session, program_data.get("name"), weeks=program_data.get("weeks", 4),
            days_per_week=program_data.get("days_per_week", 3),
            goal=program_data.get("goal", "hypertrophy"),
            notes=program_data.get("notes", ""),
            start_date=_parse_date(program_data.get("start_date")),
        )
        for day_data in program_data.get("days", []) or []:
            plan_index = day_data.get("plan_index")
            plan_id = None
            if plan_index is not None:
                try:
                    plan_id = imported_plans[int(plan_index)].id
                except (IndexError, ValueError, TypeError):
                    plan_id = None
            programs_service.set_program_day(
                session, program.id, int(day_data.get("week_index", 0)),
                int(day_data.get("day_index", 0)), plan_id=plan_id,
                title=day_data.get("title", ""))
    session.flush()
    return {
        "plans": len(imported_plans),
        "workouts": len(_require_list(payload, "workouts")),
        "measurements": len(_require_list(payload, "measurements")),
        "custom_exercises": len(imported_custom),
    }


def export_workouts_csv(session, catalogue=None):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "workout_id", "workout_name", "started_at", "finished_at", "exercise_id",
        "exercise_name", "set_position", "set_type", "weight_kg", "reps",
        "duration_seconds", "distance_m", "rpe", "completed",
    ])
    for workout in training.list_workouts(session):
        for exercise in training._sorted_exercises(workout):
            info = training._catalogue_info(catalogue, exercise.exercise_id)
            for wset in training._sorted_sets(exercise):
                writer.writerow([
                    workout.id, workout.name, _iso(workout.started_at),
                    _iso(workout.finished_at), exercise.exercise_id,
                    info["name"], wset.position, wset.set_type,
                    wset.weight if wset.weight is not None else "",
                    wset.reps if wset.reps is not None else "",
                    wset.duration_seconds if wset.duration_seconds is not None else "",
                    wset.distance_m if wset.distance_m is not None else "",
                    wset.rpe if wset.rpe is not None else "",
                    "1" if wset.completed else "0",
                ])
    return output.getvalue()
