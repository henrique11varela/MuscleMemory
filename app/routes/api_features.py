"""JSON API for settings, measurements, custom exercises, progress, sync helpers."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, Response, current_app, jsonify, request

from ..services import (
    export,
    library,
    measurements as measurements_service,
    plan_generator,
    progress,
    programs as programs_service,
    settings as settings_service,
)
from ..services.training import (
    UNSET,
    ConflictError,
    NotFoundError,
    TrainingError,
    ValidationError,
)

api_features = Blueprint("api_features", __name__)


def _catalogue():
    return current_app.extensions["catalogue"]


def _session():
    return current_app.extensions["db"].session


def _body(required=True):
    data = request.get_json(silent=True)
    if data is None:
        if required:
            raise ValidationError("JSON body required")
        return {}
    if not isinstance(data, dict):
        raise ValidationError("JSON object required")
    return data


@api_features.errorhandler(TrainingError)
def handle_training_error(error):
    current_app.extensions["db"].session.rollback()
    payload = {"error": error.message}
    if isinstance(error, ConflictError) and error.active_id is not None:
        payload["active_id"] = error.active_id
    return jsonify(payload), error.status


@api_features.errorhandler(settings_service.SettingsError)
def handle_settings_error(error):
    current_app.extensions["db"].session.rollback()
    return jsonify({"error": str(error)}), 422


# --------------------------------------------------------------------------- #
# settings


@api_features.get("/settings")
def get_settings():
    return jsonify(settings_service.get_settings(_session()))


@api_features.patch("/settings")
def update_settings():
    body = _body()
    unknown = [key for key in body if key not in settings_service.DEFAULT_SETTINGS]
    if unknown:
        raise settings_service.SettingsError("unknown setting: %s" % unknown[0])
    session = _session()
    result = settings_service.update_settings(session, **body)
    session.commit()
    return jsonify(result)


# --------------------------------------------------------------------------- #
# measurements


@api_features.get("/measurements")
def list_measurements():
    session = _session()
    rows = measurements_service.list_measurements(session)
    return jsonify({
        "measurements": [measurements_service.measurement_to_dict(row) for row in rows],
        "latest": measurements_service.measurement_to_dict(rows[0]) if rows else None,
    })


@api_features.post("/measurements")
def create_measurement():
    session = _session()
    body = _body()
    fields = {key: body[key] for key in body if key not in ("date", "client_id")}
    row = measurements_service.create_measurement(
        session, body.get("date"), client_id=body.get("client_id"), **fields)
    session.commit()
    return jsonify(measurements_service.measurement_to_dict(row)), 201


@api_features.patch("/measurements/<int:measurement_id>")
def update_measurement(measurement_id):
    session = _session()
    body = _body()
    kwargs = {}
    if "date" in body and body["date"]:
        kwargs["date"] = body["date"]
    if "note" in body:
        kwargs["note"] = body["note"]
    for key in measurements_service.MEASUREMENT_FIELDS:
        if key in body:
            kwargs[key] = body[key]
    row = measurements_service.update_measurement(session, measurement_id, **kwargs)
    session.commit()
    return jsonify(measurements_service.measurement_to_dict(row))


@api_features.delete("/measurements/<int:measurement_id>")
def delete_measurement(measurement_id):
    session = _session()
    measurements_service.delete_measurement(session, measurement_id)
    session.commit()
    return "", 204


# --------------------------------------------------------------------------- #
# custom exercises & favorites


@api_features.get("/custom-exercises")
def list_custom_exercises():
    include_archived = request.args.get("archived") == "1"
    rows = library.list_custom_exercises(_session(), include_archived=include_archived)
    return jsonify({"custom_exercises": [library.custom_to_dict(row) for row in rows]})


@api_features.post("/custom-exercises")
def create_custom_exercise():
    session = _session()
    body = _body()
    row = library.create_custom_exercise(
        session, body.get("name"),
        pattern=body.get("pattern", "accessory"),
        primary_muscles=body.get("primaryMuscles") or body.get("primary_muscles"),
        secondary_muscles=body.get("secondaryMuscles") or body.get("secondary_muscles"),
        equipment=body.get("equipment"),
        tracking=body.get("tracking", "weight_reps"),
        level=body.get("level", "beginner"),
        mechanics=body.get("mechanics", "compound"),
        instructions=body.get("instructions"),
        notes=body.get("notes", ""),
        archived=body.get("archived", False),
    )
    session.commit()
    return jsonify(library.custom_to_dict(row)), 201


@api_features.patch("/custom-exercises/<int:custom_id>")
def update_custom_exercise(custom_id):
    session = _session()
    body = _body()
    kwargs = {}
    mapping = {
        "name": "name", "pattern": "pattern", "primaryMuscles": "primary_muscles",
        "secondaryMuscles": "secondary_muscles", "equipment": "equipment",
        "tracking": "tracking", "level": "level", "mechanics": "mechanics",
        "instructions": "instructions", "notes": "notes",
    }
    for key, arg in mapping.items():
        if key in body:
            kwargs[arg] = body[key]
    if "archived" in body:
        library.set_custom_archived(session, custom_id, body["archived"])
    row = library.get_custom_exercise(session, custom_id)
    if kwargs:
        row = library.update_custom_exercise(session, custom_id, **kwargs)
    session.commit()
    return jsonify(library.custom_to_dict(row))


@api_features.delete("/custom-exercises/<int:custom_id>")
def archive_custom_exercise(custom_id):
    session = _session()
    row = library.set_custom_archived(session, custom_id, True)
    session.commit()
    return jsonify(library.custom_to_dict(row))


@api_features.get("/favorites")
def list_favorites():
    return jsonify({"favorites": library.list_favorites(_session())})


@api_features.post("/exercises/<exercise_id>/favorite")
def favorite_exercise(exercise_id):
    session = _session()
    body = _body(required=False)
    entry = library.get_library_exercise(session, _catalogue(), exercise_id)
    if entry is None:
        raise NotFoundError("exercise not found")
    if "favorite" in body:
        state = library.set_favorite(session, exercise_id, bool(body["favorite"]))
    else:
        state = library.toggle_favorite(session, exercise_id)
    session.commit()
    return jsonify({"exercise_id": exercise_id, "favorite": state})


# --------------------------------------------------------------------------- #
# progress


@api_features.get("/progress/overview")
def progress_overview():
    session = _session()
    raw_days = request.args.get("days")
    if raw_days in (None, ""):
        days = 90
    else:
        try:
            days = int(raw_days)
        except (TypeError, ValueError):
            raise ValidationError("days must be an integer")
    return jsonify(progress.overview(session, days=days, catalogue=_catalogue()))


@api_features.get("/progress/calendar")
def progress_calendar():
    today = date.today()
    year = int(request.args.get("year", today.year))
    month = int(request.args.get("month", today.month))
    return jsonify(progress.calendar_month(_session(), year, month))


@api_features.get("/progress/muscles")
def progress_muscles():
    days = request.args.get("days")
    days = int(days) if days else None
    return jsonify({
        "muscles": progress.muscle_distribution(_session(), _catalogue(), days=days)
    })


@api_features.get("/progress/records")
def progress_records():
    return jsonify({"records": progress.personal_records(_session(), _catalogue())})


@api_features.get("/progress/weekly")
def progress_weekly():
    weeks = int(request.args.get("weeks", 12))
    return jsonify({"weeks": progress.weekly_series(_session(), weeks=weeks)})


@api_features.get("/progress/exercises/<exercise_id>/chart")
def exercise_chart(exercise_id):
    session = _session()
    if library.get_library_exercise(session, _catalogue(), exercise_id) is None:
        raise NotFoundError("exercise not found")
    metric = request.args.get("metric", "1rm")
    range_key = request.args.get("range", "all")
    return jsonify(progress.exercise_chart(session, exercise_id, metric=metric,
                                           range_key=range_key))


@api_features.get("/workouts/<int:workout_id>/prs")
def workout_prs(workout_id):
    return jsonify({"prs": progress.workout_prs(_session(), workout_id)})


# --------------------------------------------------------------------------- #
# calculators


@api_features.get("/calculators/plate")
def calculator_plate():
    from core.calculators import plate_math

    try:
        weight = float(request.args.get("weight", ""))
    except ValueError:
        raise ValidationError("weight is required")
    settings = settings_service.get_settings(_session())
    try:
        bar = float(request.args.get("bar", settings["bar_weight"]))
        plates_arg = request.args.get("plates")
        plates = None
        if plates_arg:
            plates = [float(item) for item in plates_arg.split(",") if item.strip()]
    except ValueError:
        raise ValidationError("bar and plates must be numbers")
    try:
        return jsonify(plate_math(weight, bar_weight=bar, plates=plates))
    except ValueError as error:
        raise ValidationError(str(error))


@api_features.get("/calculators/1rm")
def calculator_1rm():
    from core.calculators import brzycki_1rm, epley_1rm, percent_table

    try:
        weight = float(request.args.get("weight", ""))
        reps = int(request.args.get("reps", ""))
    except ValueError:
        raise ValidationError("weight and reps are required")
    if weight <= 0 or reps < 1:
        raise ValidationError("weight and reps must be positive")
    epley = round(epley_1rm(weight, reps), 1)
    brzycki = round(brzycki_1rm(weight, reps), 1)
    return jsonify({"epley": epley, "brzycki": brzycki,
                    "percent_table": percent_table(epley)})


# --------------------------------------------------------------------------- #
# export / import


@api_features.get("/export")
def export_json():
    return jsonify(export.export_data(_session()))


@api_features.get("/export/workouts.csv")
def export_csv():
    text = export.export_workouts_csv(_session(), _catalogue())
    return Response(text, mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=workouts.csv"})


@api_features.post("/import")
def import_json():
    session = _session()
    body = _body()
    mode = body.get("mode", "merge")
    backup = body.get("data", body.get("backup"))
    if backup is None:
        raise ValidationError("data is required")
    result = export.import_data(session, backup, mode=mode, catalogue=_catalogue())
    session.commit()
    return jsonify(result)


# --------------------------------------------------------------------------- #
# programs & generator


@api_features.get("/programs")
def list_programs():
    session = _session()
    rows = programs_service.list_programs(session)
    return jsonify({"programs": [
        programs_service.program_to_dict(session, program) for program in rows]})


@api_features.post("/programs")
def create_program():
    session = _session()
    body = _body()
    program = programs_service.create_program(
        session, body.get("name"), weeks=body.get("weeks", 4),
        days_per_week=body.get("days_per_week", 3),
        goal=body.get("goal", "hypertrophy"), notes=body.get("notes", ""),
        start_date=body.get("start_date"),
        schedule_days=body["schedule_days"] if "schedule_days" in body
        else programs_service.UNSET)
    session.commit()
    return jsonify(programs_service.program_to_dict(session, program)), 201


@api_features.get("/programs/today")
def programs_today():
    return jsonify({"schedule": programs_service.today_schedule(
        _session(), catalogue=_catalogue())})


@api_features.get("/programs/<int:program_id>")
def get_program(program_id):
    session = _session()
    program = programs_service.get_program(session, program_id)
    return jsonify(programs_service.program_to_dict(session, program))


@api_features.patch("/programs/<int:program_id>")
def update_program(program_id):
    session = _session()
    body = _body()
    none = programs_service.UNSET
    kwargs = dict(
        name=body.get("name", none) if "name" in body else none,
        notes=body.get("notes", none) if "notes" in body else none,
        goal=body.get("goal", none) if "goal" in body else none,
        start_date=body.get("start_date", none) if "start_date" in body else none,
        weeks=body.get("weeks", none) if "weeks" in body else none,
        days_per_week=body.get("days_per_week", none)
        if "days_per_week" in body else none,
        schedule_days=body.get("schedule_days", none)
        if "schedule_days" in body else none,
    )
    program = programs_service.update_program(session, program_id, **kwargs)
    session.commit()
    return jsonify(programs_service.program_to_dict(session, program))


@api_features.delete("/programs/<int:program_id>")
def delete_program(program_id):
    session = _session()
    programs_service.delete_program(session, program_id)
    session.commit()
    return "", 204


@api_features.post("/programs/<int:program_id>/days")
def set_program_day(program_id):
    session = _session()
    body = _body()
    kwargs = {}
    for key in ("plan_id", "title", "override_date", "skipped"):
        if key in body:
            kwargs[key] = body[key]
    programs_service.set_program_day(
        session, program_id, body.get("week_index"), body.get("day_index"),
        **kwargs)
    session.commit()
    program = programs_service.get_program(session, program_id)
    return jsonify(programs_service.program_to_dict(session, program))


@api_features.get("/programs/<int:program_id>/progress")
def program_progress(program_id):
    session = _session()
    program = programs_service.get_program(session, program_id)
    return jsonify(programs_service.program_progress(session, program))


@api_features.post("/programs/generate")
def generate_program():
    session = _session()
    body = _body(required=False)
    generated = plan_generator.generate_program(
        _catalogue(),
        days_per_week=body.get("days_per_week", 3),
        goal=body.get("goal", "hypertrophy"),
        equipment=body.get("equipment") or None,
        home_only=body.get("home_only", True),
        level=body.get("level") or None,
        weeks=body.get("weeks", 4),
        schedule_days=body["schedule_days"] if "schedule_days" in body
        else programs_service.UNSET,
    )
    if body.get("save"):
        program = plan_generator.create_program_from_generated(
            session, generated, _catalogue(), start_date=body.get("start_date"))
        session.commit()
        return jsonify({"program": programs_service.program_to_dict(session, program),
                        "generated": generated}), 201
    return jsonify({"generated": generated})
