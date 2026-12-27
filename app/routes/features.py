"""Pages: progress, measurements, settings, custom exercises and programs."""

from __future__ import annotations

import json
from datetime import date

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from ..services import (
    default_plans,
    export,
    library,
    measurements as measurements_service,
    plan_generator,
    progress,
    programs as programs_service,
    settings as settings_service,
    training,
)
from ..services.training import NotFoundError, TrainingError, ValidationError

features = Blueprint("features", __name__)


def _catalogue():
    return current_app.extensions["catalogue"]


def _session():
    return current_app.extensions["db"].session


@features.errorhandler(TrainingError)
def handle_error(error):
    _session().rollback()
    if isinstance(error, NotFoundError):
        return render_template("404.html"), 404
    status = error.status
    if status == 422:
        status = 400
    return error.message, status


def _form_list(name):
    return request.form.get(name, "")


def _form_float(name):
    raw = request.form.get(name)
    if raw is None or str(raw).strip() == "":
        return None
    return raw


def _render_settings(error=None, status=200, message=None):
    session = _session()
    return render_template(
        "settings.html",
        current_settings=settings_service.get_settings(session),
        error=error,
        message=message,
        export_data=None,
    ), status


def _render_welcome(error=None, status=200):
    session = _session()
    return render_template(
        "welcome.html",
        current_settings=settings_service.get_settings(session),
        error=error,
    ), status


@features.get("/welcome")
def welcome():
    return _render_welcome()


@features.post("/welcome")
def complete_onboarding():
    session = _session()
    form = request.form
    if form.get("skip"):
        settings_service.update_settings(session, onboarding_done=True)
        session.commit()
        return redirect(url_for("pages.home"))
    changes = {"onboarding_done": True}
    for key in ("theme", "week_start"):
        if key in form:
            changes[key] = form.get(key)
    for key in ("default_rest_seconds", "weekly_goal", "bar_weight"):
        if key in form:
            changes[key] = form.get(key)
    if "plates" in form:
        changes["plates"] = form.get("plates")
    try:
        settings_service.update_settings(session, **changes)
    except settings_service.SettingsError as error:
        session.rollback()
        return _render_welcome(error=str(error), status=400)
    default_plans.seed_default_plans(session, _catalogue())
    session.commit()
    return redirect(url_for("pages.home"))


# --------------------------------------------------------------------------- #
# progress


@features.get("/progress")
def progress_page():
    session = _session()
    today = date.today()
    year = int(request.args.get("year", today.year))
    month = int(request.args.get("month", today.month))
    days = int(request.args.get("days", 90))
    catalogue = _catalogue()
    current_settings = settings_service.get_settings(session)
    selected_day = request.args.get("day") or None
    if selected_day:
        try:
            from datetime import datetime as _dt
            selected_day = _dt.strptime(selected_day, "%Y-%m-%d").date().isoformat()
        except ValueError:
            selected_day = None
    data = progress.overview(session, today=today, settings=current_settings,
                             days=days, catalogue=catalogue)
    calendar_data = progress.calendar_month(session, year, month, today=today)
    muscles = progress.muscle_distribution(session, catalogue, days=days, today=today)
    records = progress.personal_records(session, catalogue)
    weekly = progress.weekly_series(session, weeks=12, today=today,
                                    settings=current_settings)
    return render_template(
        "progress.html",
        overview=data,
        calendar=calendar_data,
        muscles=muscles,
        records=records[:12],
        weekly=weekly,
        days=days,
        year=year,
        month=month,
        selected_day=selected_day,
    )


# --------------------------------------------------------------------------- #
# measurements


@features.get("/measurements")
def measurements_page():
    session = _session()
    rows = measurements_service.list_measurements(session)
    metric = request.args.get("metric", "weight_kg")
    if metric not in measurements_service.MEASUREMENT_FIELDS:
        metric = "weight_kg"
    series = measurements_service.series(session, metric)
    return render_template(
        "measurements.html",
        rows=[measurements_service.measurement_to_dict(row) for row in rows],
        series=series,
        metric=metric,
        metric_label=measurements_service.metric_label(metric),
        metric_unit=measurements_service.metric_unit(metric),
        metrics=[(name, measurements_service.metric_label(name))
                 for name in measurements_service.MEASUREMENT_FIELDS],
        fields=measurements_service.MEASUREMENT_FIELDS,
    )


def _measurement_form_kwargs():
    units = settings_service.get_settings(_session())["units"]
    fields = {}
    raw = request.form.get("weight")
    if raw is not None and str(raw).strip() != "":
        try:
            fields["weight_kg"] = settings_service.parse_weight_input(raw, units)
        except settings_service.SettingsError as error:
            raise ValidationError(str(error))
    else:
        fields["weight_kg"] = None
    for name in measurements_service.MEASUREMENT_FIELDS:
        if name == "weight_kg":
            continue
        fields[name] = request.form.get(name)
    fields["note"] = request.form.get("note", "")
    return fields


@features.post("/measurements")
def add_measurement():
    session = _session()
    fields = _measurement_form_kwargs()
    measurements_service.create_measurement(
        session, request.form.get("date") or date.today().isoformat(), **fields)
    session.commit()
    return redirect(url_for("features.measurements_page"))


@features.post("/measurements/<int:measurement_id>")
def edit_measurement(measurement_id):
    session = _session()
    fields = _measurement_form_kwargs()
    measurements_service.update_measurement(
        session, measurement_id, date=request.form.get("date"), **fields)
    session.commit()
    return redirect(url_for("features.measurements_page"))


@features.post("/measurements/<int:measurement_id>/delete")
def delete_measurement(measurement_id):
    session = _session()
    measurements_service.delete_measurement(session, measurement_id)
    session.commit()
    return redirect(url_for("features.measurements_page"))


# --------------------------------------------------------------------------- #
# settings, export/import


@features.get("/settings")
def settings_page():
    return _render_settings(
        message=request.args.get("message"),
        status=200,
        **({"error": request.args.get("error")} if request.args.get("error") else {}))


@features.post("/settings")
def save_settings():
    session = _session()
    form = request.form
    changes = {}
    simple = ("units", "theme", "week_start", "bar_weight")
    for key in simple:
        if key in form:
            changes[key] = form.get(key)
    for key in ("default_rest_seconds", "weekly_goal"):
        if key in form:
            changes[key] = form.get(key)
    if "plates" in form:
        changes["plates"] = form.get("plates")
    for key in ("auto_start_rest", "sound", "vibration"):
        if key in form or form.get("_present"):
            changes[key] = key in form
    # boolean checkboxes are always submitted from the settings form
    if request.form.get("section") == "settings":
        for key in ("auto_start_rest", "sound", "vibration"):
            changes[key] = key in form
    try:
        settings_service.update_settings(session, **changes)
    except settings_service.SettingsError as error:
        session.rollback()
        return _render_settings(error=str(error), status=400)
    session.commit()
    return redirect(url_for("features.settings_page", message="Settings saved"))


@features.get("/settings/export")
def export_page():
    session = _session()
    payload = export.export_data(session)
    return Response(
        json.dumps(payload, indent=2),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=muscle-memory-backup.json"},
    )


@features.get("/settings/export.csv")
def export_csv_page():
    session = _session()
    text = export.export_workouts_csv(session, _catalogue())
    return Response(
        text, mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=workouts.csv"},
    )


@features.post("/settings/import")
def import_page():
    session = _session()
    mode = request.form.get("mode", "merge")
    raw = request.form.get("backup_json") or ""
    upload = request.files.get("file")
    if upload and upload.filename:
        raw = upload.read().decode("utf-8", errors="replace")
    if not raw.strip():
        return _render_settings(error="Choose a backup file or paste JSON", status=400)
    try:
        payload = json.loads(raw)
    except ValueError:
        return _render_settings(error="Backup is not valid JSON", status=400)
    try:
        result = export.import_data(session, payload, mode=mode, catalogue=_catalogue())
    except ValidationError as error:
        session.rollback()
        return _render_settings(error=error.message, status=400)
    session.commit()
    return redirect(url_for("features.settings_page",
                            message="Imported %d plan(s), %d workout(s)" % (
                                result["plans"], result["workouts"])))


# --------------------------------------------------------------------------- #
# custom exercises


def _custom_form_context(row=None, error=None, status=200):
    return render_template(
        "custom_exercise_form.html",
        row=row,
        error=error,
        patterns=sorted(library.ALLOWED_PATTERNS),
        levels=sorted(library.ALLOWED_LEVELS),
        mechanics=sorted(library.ALLOWED_MECHANICS),
        trackings=sorted(library.ALLOWED_TRACKING),
        equipment_options=sorted(library.ALLOWED_EQUIPMENT),
    ), status


def _custom_payload_from_form():
    instructions = [line.strip() for line in
                    request.form.get("instructions", "").splitlines() if line.strip()]
    return {
        "name": request.form.get("name", ""),
        "pattern": request.form.get("pattern", "accessory"),
        "primary_muscles": request.form.get("primary_muscles", ""),
        "secondary_muscles": request.form.get("secondary_muscles", ""),
        "equipment": request.form.get("equipment", ""),
        "tracking": request.form.get("tracking", "weight_reps"),
        "level": request.form.get("level", "beginner"),
        "mechanics": request.form.get("mechanics", "compound"),
        "instructions": instructions,
        "notes": request.form.get("notes", ""),
    }


@features.get("/exercises/new")
def new_custom_exercise():
    return _custom_form_context()


@features.post("/exercises/new")
def create_custom_exercise():
    session = _session()
    payload = _custom_payload_from_form()
    try:
        row = library.create_custom_exercise(
            session, payload["name"], pattern=payload["pattern"],
            primary_muscles=payload["primary_muscles"],
            secondary_muscles=payload["secondary_muscles"],
            equipment=payload["equipment"], tracking=payload["tracking"],
            level=payload["level"], mechanics=payload["mechanics"],
            instructions=payload["instructions"], notes=payload["notes"])
    except ValidationError as error:
        session.rollback()
        return _custom_form_context(row=payload, error=error.message, status=400)
    session.commit()
    return redirect(url_for("pages.exercise_detail",
                            exercise_id=library.custom_to_entry(row)["id"]))


@features.get("/exercises/<int:custom_id>/edit")
def edit_custom_exercise(custom_id):
    data = library.custom_to_dict(library.get_custom_exercise(_session(), custom_id))
    row = {
        "id": data["id"],
        "name": data["name"],
        "pattern": data["pattern"],
        "primary_muscles": ", ".join(data["primaryMuscles"]),
        "secondary_muscles": ", ".join(data["secondaryMuscles"]),
        "equipment": ", ".join(data["equipment"]),
        "tracking": data["tracking"],
        "level": data["level"],
        "mechanics": data["mechanics"],
        "instructions": "\n".join(data["instructions"]),
        "notes": data["notes"],
    }
    return _custom_form_context(row=row)


@features.post("/exercises/<int:custom_id>/edit")
def update_custom_exercise(custom_id):
    session = _session()
    payload = _custom_payload_from_form()
    try:
        row = library.update_custom_exercise(
            session, custom_id, name=payload["name"], pattern=payload["pattern"],
            primary_muscles=payload["primary_muscles"],
            secondary_muscles=payload["secondary_muscles"],
            equipment=payload["equipment"], tracking=payload["tracking"],
            level=payload["level"], mechanics=payload["mechanics"],
            instructions=payload["instructions"], notes=payload["notes"])
    except ValidationError as error:
        session.rollback()
        row = library.custom_to_dict(library.get_custom_exercise(session, custom_id))
        return _custom_form_context(row=row, error=error.message, status=400)
    session.commit()
    return redirect(url_for("pages.exercise_detail",
                            exercise_id=library.custom_to_entry(row)["id"]))


@features.post("/exercises/<int:custom_id>/archive")
def archive_custom_exercise(custom_id):
    session = _session()
    row = library.set_custom_archived(session, custom_id, True)
    session.commit()
    return redirect(url_for("pages.exercises"))


@features.post("/exercises/<exercise_id>/favorite")
def toggle_favorite(exercise_id):
    session = _session()
    if library.get_library_exercise(session, _catalogue(), exercise_id) is None:
        abort(404)
    library.toggle_favorite(session, exercise_id)
    session.commit()
    next_url = request.form.get("next") or ""
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("pages.exercise_detail", exercise_id=exercise_id))


# --------------------------------------------------------------------------- #
# programs & generator


@features.get("/programs")
def programs_page():
    session = _session()
    rows = [programs_service.program_to_dict(session, program)
            for program in programs_service.list_programs(session)]
    today_schedule = programs_service.today_schedule(session, catalogue=_catalogue())
    return render_template("programs.html", programs=rows,
                           today_schedule=today_schedule)


@features.post("/programs")
def create_program():
    session = _session()
    raw_days = request.form.getlist("schedule_days")
    schedule_days = (raw_days if raw_days else programs_service.UNSET)
    program = programs_service.create_program(
        session, request.form.get("name"),
        weeks=request.form.get("weeks", 4),
        days_per_week=request.form.get("days_per_week", 3),
        goal=request.form.get("goal", "hypertrophy"),
        notes=request.form.get("notes", ""),
        start_date=request.form.get("start_date") or None,
        schedule_days=schedule_days)
    session.commit()
    return redirect(url_for("features.program_detail", program_id=program.id))


@features.get("/programs/generate")
def generate_program_page():
    session = _session()
    raw_schedule = request.args.getlist("schedule_days")
    defaults = {
        "days_per_week": request.args.get("days_per_week", "3"),
        "goal": request.args.get("goal", "hypertrophy"),
        "equipment": request.args.get("equipment", ""),
        "home_only": request.args.get("home_only", "1") == "1",
        "level": request.args.get("level", ""),
        "weeks": request.args.get("weeks", "4"),
        "schedule_days": raw_schedule,
    }
    generated = None
    error = None
    if request.args.get("preview") == "1":
        try:
            generated = plan_generator.generate_program(
                _catalogue(), days_per_week=defaults["days_per_week"],
                goal=defaults["goal"], equipment=defaults["equipment"] or None,
                home_only=defaults["home_only"], level=defaults["level"] or None,
                weeks=defaults["weeks"],
                schedule_days=raw_schedule if raw_schedule else programs_service.UNSET)
            defaults["schedule_days"] = [str(n) for n in generated["schedule_days"]]
        except TrainingError as exc:
            error = exc.message
    else:
        try:
            defaults["schedule_days"] = [
                str(n) for n in programs_service.default_schedule_days(
                    int(defaults["days_per_week"]))]
        except (TypeError, ValueError):
            defaults["schedule_days"] = []
    return render_template("generate_program.html", defaults=defaults,
                           generated=generated, error=error,
                           goals=plan_generator.GOALS,
                           catalogue=_catalogue(),
                           weekday_names=programs_service.WEEKDAY_NAMES)


@features.post("/programs/generate")
def generate_program_save():
    session = _session()
    try:
        raw_schedule = request.form.getlist("schedule_days")
        generated = plan_generator.generate_program(
            _catalogue(),
            days_per_week=request.form.get("days_per_week", 3),
            goal=request.form.get("goal", "hypertrophy"),
            equipment=request.form.get("equipment") or None,
            home_only=bool(request.form.get("home_only")),
            level=request.form.get("level") or None,
            weeks=request.form.get("weeks", 4),
            schedule_days=raw_schedule if raw_schedule else programs_service.UNSET)
        program = plan_generator.create_program_from_generated(
            session, generated, _catalogue(),
            start_date=request.form.get("start_date") or None)
    except TrainingError as error:
        session.rollback()
        return render_template("generate_program.html",
                               defaults=request.form.to_dict(),
                               generated=None, error=error.message,
                               goals=plan_generator.GOALS,
                               catalogue=_catalogue(),
                               weekday_names=programs_service.WEEKDAY_NAMES), 400
    session.commit()
    return redirect(url_for("features.program_detail", program_id=program.id))


@features.get("/programs/<int:program_id>")
def program_detail(program_id):
    session = _session()
    program = programs_service.program_to_dict(
        session, programs_service.get_program(session, program_id))
    plans = training.list_plans(session)
    weeks = sorted({day["week_index"] for day in program["days"]})
    return render_template("program_edit.html", program=program, plans=plans,
                           weeks=weeks, weekday_names=programs_service.WEEKDAY_NAMES)


@features.post("/programs/<int:program_id>")
def update_program(program_id):
    session = _session()
    kwargs = {
        "name": request.form.get("name"),
        "notes": request.form.get("notes", ""),
        "goal": request.form.get("goal", "hypertrophy"),
        "start_date": request.form.get("start_date") or None,
    }
    if "weeks" in request.form:
        kwargs["weeks"] = request.form.get("weeks")
    if "days_per_week" in request.form:
        kwargs["days_per_week"] = request.form.get("days_per_week")
    if "schedule_present" in request.form or "schedule_days" in request.form:
        raw_days = request.form.getlist("schedule_days")
        kwargs["schedule_days"] = raw_days if raw_days else None
    programs_service.update_program(session, program_id, **kwargs)
    session.commit()
    return redirect(url_for("features.program_detail", program_id=program_id))


@features.post("/programs/<int:program_id>/days")
def update_program_day(program_id):
    session = _session()
    plan_id = request.form.get("plan_id")
    plan_id = int(plan_id) if plan_id not in (None, "") else None
    programs_service.set_program_day(
        session, program_id, request.form.get("week_index"),
        request.form.get("day_index"), plan_id=plan_id,
        title=request.form.get("title"))
    session.commit()
    return redirect(url_for("features.program_detail", program_id=program_id))


@features.post("/programs/<int:program_id>/days/schedule")
def update_program_day_schedule(program_id):
    session = _session()
    if request.form.get("reset"):
        programs_service.set_program_day(
            session, program_id, request.form.get("week_index"),
            request.form.get("day_index"), override_date=None, skipped=False)
    else:
        programs_service.set_program_day(
            session, program_id, request.form.get("week_index"),
            request.form.get("day_index"),
            override_date=request.form.get("override_date") or None,
            skipped=bool(request.form.get("skipped")))
    session.commit()
    return redirect(url_for("features.program_detail", program_id=program_id))


@features.post("/programs/<int:program_id>/delete")
def delete_program(program_id):
    session = _session()
    programs_service.delete_program(session, program_id)
    session.commit()
    return redirect(url_for("features.programs_page"))
