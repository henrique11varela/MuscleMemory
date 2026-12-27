"""Server-rendered pages for plans (routines) and workouts (sessions)."""

from __future__ import annotations

from datetime import datetime

from flask import (
    Blueprint,
    current_app,
    redirect,
    render_template,
    request,
    url_for,
)

from ..services import (
    default_plans,
    library,
    progress,
    settings as settings_service,
    training,
)
from ..services.training import (
    UNSET,
    ConflictError,
    NotFoundError,
    TrainingError,
    ValidationError,
)

plans = Blueprint("plans", __name__)


def _catalogue():
    return current_app.extensions["catalogue"]


def _session():
    return current_app.extensions["db"].session


@plans.errorhandler(TrainingError)
def handle_error(error):
    _session().rollback()
    if isinstance(error, NotFoundError):
        return render_template("404.html"), 404
    status = error.status
    if status == 422:
        status = 400
    return error.message, status


def _form_int(name, default=None):
    raw = request.values.get(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _form_weight(name="weight", default=UNSET):
    if name not in request.form:
        return default
    raw = request.form.get(name)
    units = settings_service.get_settings(_session())["units"]
    try:
        return settings_service.parse_weight_input(raw, units)
    except settings_service.SettingsError as error:
        raise ValidationError(str(error))


def _form_optional_int(name):
    raw = request.form.get(name)
    if raw is None or str(raw).strip() == "":
        return None
    return int(raw)


def _form_optional_float(name):
    raw = request.form.get(name)
    if raw is None or str(raw).strip() == "":
        return None
    return raw


def _form_datetime(name, default=UNSET):
    if name not in request.form:
        return default
    raw = request.form.get(name)
    if raw is None or str(raw).strip() == "":
        return None
    text = str(raw).strip()
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValidationError("%s must be a valid datetime" % name)


# --------------------------------------------------------------------------- #
# plans


@plans.get("/plans")
def plans_index():
    session = _session()
    catalogue = _catalogue()
    plan_list = [training.plan_to_dict(plan, catalogue)
                 for plan in training.list_plans(session)]
    active = training.active_workout(session)
    return render_template(
        "plans.html",
        plans=plan_list,
        starter_plans=default_plans.list_templates(catalogue),
        existing_names={plan["name"] for plan in plan_list},
        active_workout=training.workout_to_dict(active, catalogue) if active else None,
    )


@plans.post("/plans/templates/<slug>")
def add_starter_plan(slug):
    session = _session()
    catalogue = _catalogue()
    plan = default_plans.add_default_plan(session, catalogue, slug)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plans")
def create_plan():
    session = _session()
    plan = training.create_plan(session, request.form.get("name", ""),
                                request.form.get("notes", ""))
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.get("/plans/<int:plan_id>")
def plan_detail(plan_id):
    session = _session()
    catalogue = _catalogue()
    plan = training.get_plan(session, plan_id)
    query = request.args.get("q", "").strip()
    results = catalogue.search(query, limit=10) if query else []
    active = training.active_workout(session)
    return render_template(
        "plan_edit.html",
        plan=training.plan_to_dict(plan, catalogue),
        search_results=results,
        recent_entries=library.recent_exercises(session, catalogue, limit=5),
        favorite_entries=library.favorite_exercises(session, catalogue),
        q=query,
        active_workout=training.workout_to_dict(active, catalogue) if active else None,
    )


@plans.post("/plans/<int:plan_id>")
def update_plan(plan_id):
    session = _session()
    training.update_plan(
        session, plan_id,
        name=request.form.get("name", UNSET),
        notes=request.form.get("notes", UNSET),
    )
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan_id))


@plans.post("/plans/<int:plan_id>/delete")
def delete_plan(plan_id):
    session = _session()
    training.delete_plan(session, plan_id)
    session.commit()
    return redirect(url_for("plans.plans_index"))


@plans.post("/plans/<int:plan_id>/duplicate")
def duplicate_plan(plan_id):
    session = _session()
    copy = training.duplicate_plan(session, plan_id)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=copy.id))


@plans.post("/plans/<int:plan_id>/exercises")
def add_plan_exercise(plan_id):
    session = _session()
    training.add_plan_exercise(
        session, plan_id,
        request.form.get("exercise_id"),
        _catalogue(),
        rest_seconds=_form_int("rest_seconds", 90),
    )
    session.commit()
    next_url = request.form.get("next") or ""
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("plans.plan_detail", plan_id=plan_id))


@plans.post("/plan-exercises/<int:plan_exercise_id>")
def update_plan_exercise(plan_exercise_id):
    session = _session()
    exercise = training.update_plan_exercise(
        session, plan_exercise_id,
        rest_seconds=_form_int("rest_seconds", UNSET),
        notes=request.form.get("notes", UNSET),
    )
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=exercise.plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/sets")
def add_plan_set(plan_exercise_id):
    session = _session()
    pset = training.add_plan_set(
        session, plan_exercise_id,
        reps_min=_form_int("reps_min", 8),
        reps_max=_form_int("reps_max", 12),
        weight=_form_weight(default=None),
        per_side=bool(request.form.get("per_side")),
        set_type=request.form.get("set_type", "normal"),
        rpe=training.UNSET if "rpe" not in request.form else
        (request.form.get("rpe") or None),
    )
    session.commit()
    return redirect(url_for("plans.plan_detail",
                            plan_id=pset.exercise.plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/delete")
def delete_plan_exercise(plan_exercise_id):
    session = _session()
    plan = training.remove_plan_exercise(session, plan_exercise_id)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/move")
def move_plan_exercise(plan_exercise_id):
    session = _session()
    direction = _form_int("direction", -1)
    plan = training.move_plan_exercise(session, plan_exercise_id, direction)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plan-sets/<int:set_id>")
def update_plan_set(set_id):
    session = _session()
    pset = training.update_plan_set(
        session, set_id,
        reps_min=_form_int("reps_min", UNSET),
        reps_max=_form_int("reps_max", UNSET),
        weight=_form_weight(),
        per_side=bool(request.form.get("per_side")),
        set_type=request.form.get("set_type", UNSET),
        rpe=(request.form.get("rpe") or None) if "rpe" in request.form else UNSET,
    )
    session.commit()
    return redirect(url_for("plans.plan_detail",
                            plan_id=pset.exercise.plan.id))


@plans.post("/plan-sets/<int:set_id>/delete")
def delete_plan_set(set_id):
    session = _session()
    plan = training.delete_plan_set(session, set_id)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plan-sets/<int:set_id>/duplicate")
def duplicate_plan_set(set_id):
    session = _session()
    pset = training.duplicate_plan_set(session, set_id)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=pset.exercise.plan.id))


@plans.post("/plan-sets/<int:set_id>/move")
def move_plan_set(set_id):
    session = _session()
    pset = training.move_plan_set(session, set_id, _form_int("direction", -1))
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=pset.exercise.plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/superset")
def toggle_plan_superset(plan_exercise_id):
    session = _session()
    exercise = session.get(training.PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    plan = training.superset_action(
        session, exercise, request.form.get("action", "toggle"))
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/move-group")
def move_plan_superset(plan_exercise_id):
    session = _session()
    exercise = session.get(training.PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    plan = training.move_superset_group(
        session, exercise, request.form.get("direction", request.args.get("direction", -1)))
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/plan-exercises/<int:plan_exercise_id>/duplicate")
def duplicate_plan_exercise(plan_exercise_id):
    session = _session()
    copy = training.duplicate_plan_exercise(session, plan_exercise_id)
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=copy.plan_id))


@plans.post("/plan-sets/<int:set_id>/copy")
def copy_plan_set(set_id):
    session = _session()
    copy = training.copy_plan_set(
        session, set_id, _form_int("target_exercise_id", 0))
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=copy.exercise.plan.id))


@plans.post("/plans/<int:plan_id>/start")
def start_from_plan(plan_id):
    session = _session()
    program_day_id = request.form.get("program_day_id") or None
    try:
        workout = training.start_workout(session, _catalogue(), plan_id=plan_id,
                                         program_day_id=program_day_id)
    except ConflictError as error:
        session.rollback()
        return redirect(url_for("plans.workout_detail", workout_id=error.active_id))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


# --------------------------------------------------------------------------- #
# workouts


@plans.get("/workouts")
def workouts_index():
    session = _session()
    catalogue = _catalogue()
    active = training.active_workout(session)
    query = request.args.get("q", "").strip()
    plan_id = request.args.get("plan_id") or None
    date_from = request.args.get("from") or None
    date_to = request.args.get("to") or None
    finished = training.finished_workouts(
        session, query=query, plan_id=plan_id, start_date=date_from,
        end_date=date_to, catalogue=catalogue)
    return render_template(
        "workouts.html",
        active_workout=training.workout_to_dict(active, catalogue) if active else None,
        workouts=[training.workout_to_dict(workout, catalogue)
                  for workout in finished],
        plans=[training.plan_to_dict(plan, catalogue)
               for plan in training.list_plans(session)],
        filters={"q": query, "plan_id": plan_id, "from": date_from or "",
                 "to": date_to or ""},
    )


@plans.post("/workouts")
def start_empty_workout():
    session = _session()
    try:
        workout = training.start_workout(session, _catalogue())
    except ConflictError as error:
        session.rollback()
        return redirect(url_for("plans.workout_detail", workout_id=error.active_id))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


def _render_workout(workout_id, status=200):
    session = _session()
    catalogue = _catalogue()
    workout = training.get_workout(session, workout_id)
    data = training.workout_to_dict(workout, catalogue)
    editable = data["active"] or request.args.get("edit") == "1"
    previous = {}
    if editable:
        for exercise in data["exercises"]:
            previous[exercise["exercise_id"]] = training.last_performance(
                session, exercise["exercise_id"], exclude_workout_id=workout.id)
    query = request.args.get("q", "").strip()
    replace_target = request.args.get("replace")
    replace_target = int(replace_target) if (replace_target or "").isdigit() else None
    results = []
    if query and editable:
        results = library.search_library(session, catalogue, query, limit=10)
    recent_entries = library.recent_exercises(session, catalogue, limit=5)
    favorite_entries = library.favorite_exercises(session, catalogue)
    prs = [] if data["active"] else progress.workout_prs(session, workout.id)
    return render_template(
        "workout.html",
        workout=data,
        editable=editable,
        previous=previous,
        search_results=results,
        recent_entries=recent_entries,
        favorite_entries=favorite_entries,
        replace_target=replace_target,
        prs=prs,
        q=query,
    ), status


@plans.get("/workouts/<int:workout_id>")
def workout_detail(workout_id):
    return _render_workout(workout_id)


@plans.post("/workouts/<int:workout_id>/finish")
def finish_workout(workout_id):
    session = _session()
    training.finish_workout(session, workout_id)
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout_id))


@plans.post("/workouts/<int:workout_id>/delete")
def delete_workout(workout_id):
    session = _session()
    training.delete_workout(session, workout_id)
    session.commit()
    return redirect(url_for("plans.workouts_index"))


@plans.post("/workouts/<int:workout_id>/exercises")
def add_workout_exercise(workout_id):
    session = _session()
    training.add_workout_exercise(
        session, workout_id,
        request.form.get("exercise_id"),
        _catalogue(),
        rest_seconds=_form_int("rest_seconds", 90),
    )
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout_id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/delete")
def delete_workout_exercise(workout_exercise_id):
    session = _session()
    workout = training.remove_workout_exercise(session, workout_exercise_id)
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/move")
def move_workout_exercise(workout_exercise_id):
    session = _session()
    direction = _form_int("direction", -1)
    workout = training.move_workout_exercise(session, workout_exercise_id, direction)
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


@plans.post("/workout-exercises/<int:workout_exercise_id>")
def update_workout_exercise(workout_exercise_id):
    session = _session()
    exercise = training.update_workout_exercise(
        session, workout_exercise_id,
        rest_seconds=_form_int("rest_seconds", UNSET),
        notes=request.form.get("notes", UNSET),
    )
    session.commit()
    return redirect(url_for("plans.workout_detail",
                            workout_id=exercise.workout.id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/sets")
def add_workout_set(workout_exercise_id):
    session = _session()
    wset = training.add_workout_set(
        session, workout_exercise_id,
        weight=_form_weight(default=None),
        reps=request.form.get("reps"),
        rpe=request.form.get("rpe") or None,
        completed=bool(request.form.get("completed")),
        duration_seconds=request.form.get("duration_seconds") or None,
        distance_m=request.form.get("distance_m") or None,
        set_type=request.form.get("set_type", "normal"),
    )
    session.commit()
    return redirect(url_for("plans.workout_detail",
                            workout_id=wset.exercise.workout.id))


@plans.post("/workout-sets/<int:set_id>")
def update_workout_set(set_id):
    session = _session()
    kwargs = {
        "completed": bool(request.form.get("completed")),
    }
    if "weight" in request.form:
        kwargs["weight"] = _form_weight("weight")
    if "reps" in request.form:
        kwargs["reps"] = request.form.get("reps")
    if "rpe" in request.form:
        kwargs["rpe"] = request.form.get("rpe")
    if "duration_seconds" in request.form:
        kwargs["duration_seconds"] = request.form.get("duration_seconds")
    if "distance_m" in request.form:
        kwargs["distance_m"] = request.form.get("distance_m")
    if "set_type" in request.form:
        kwargs["set_type"] = request.form.get("set_type")
    wset = training.update_workout_set(session, set_id, **kwargs)
    session.commit()
    return redirect(url_for("plans.workout_detail",
                            workout_id=wset.exercise.workout.id))


@plans.post("/workout-sets/<int:set_id>/delete")
def delete_workout_set(set_id):
    session = _session()
    workout = training.delete_workout_set(session, set_id)
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))



@plans.post("/workouts/<int:workout_id>")
def update_workout(workout_id):
    session = _session()
    training.update_workout(
        session, workout_id,
        name=request.form.get("name", UNSET),
        notes=request.form.get("notes", UNSET),
        started_at=_form_datetime("started_at", UNSET),
        finished_at=_form_datetime("finished_at", UNSET),
    )
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout_id))


@plans.post("/workouts/<int:workout_id>/repeat")
def repeat_workout(workout_id):
    session = _session()
    try:
        new_workout = training.repeat_workout(session, _catalogue(), workout_id)
    except ConflictError as error:
        session.rollback()
        return redirect(url_for("plans.workout_detail", workout_id=error.active_id))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=new_workout.id))


@plans.post("/workouts/<int:workout_id>/save-as-plan")
def save_workout_as_plan(workout_id):
    session = _session()
    plan = training.save_workout_as_plan(
        session, workout_id, name=request.form.get("name") or None,
        catalogue=_catalogue())
    session.commit()
    return redirect(url_for("plans.plan_detail", plan_id=plan.id))


@plans.post("/workouts/<int:workout_id>/exercises/<int:workout_exercise_id>/replace")
@plans.post("/workout-exercises/<int:workout_exercise_id>/replace")
def replace_workout_exercise(workout_id=None, workout_exercise_id=None):
    session = _session()
    exercise = training.replace_workout_exercise(
        session, workout_exercise_id, request.form.get("exercise_id"), _catalogue())
    session.commit()
    workout_id = workout_id or exercise.workout_id
    return redirect(url_for("plans.workout_detail", workout_id=workout_id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/superset")
def toggle_workout_superset(workout_exercise_id):
    session = _session()
    exercise = session.get(training.WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    workout = training.superset_action(
        session, exercise, request.form.get("action", "toggle"))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/move-group")
def move_workout_superset(workout_exercise_id):
    session = _session()
    exercise = session.get(training.WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    workout = training.move_superset_group(
        session, exercise, request.form.get("direction", request.args.get("direction", -1)))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=workout.id))


@plans.post("/workout-exercises/<int:workout_exercise_id>/duplicate")
def duplicate_workout_exercise(workout_exercise_id):
    session = _session()
    copy = training.duplicate_workout_exercise(session, workout_exercise_id)
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=copy.workout_id))


@plans.post("/workout-sets/<int:set_id>/copy")
def copy_workout_set(set_id):
    session = _session()
    copy = training.copy_workout_set(
        session, set_id, _form_int("target_exercise_id", 0))
    session.commit()
    return redirect(url_for("plans.workout_detail", workout_id=copy.exercise.workout.id))


@plans.post("/workout-sets/<int:set_id>/duplicate")
def duplicate_workout_set(set_id):
    session = _session()
    wset = training.duplicate_workout_set(session, set_id)
    session.commit()
    return redirect(url_for("plans.workout_detail",
                            workout_id=wset.exercise.workout.id))


@plans.post("/workout-sets/<int:set_id>/move")
def move_workout_set(set_id):
    session = _session()
    wset = training.move_workout_set(session, set_id, _form_int("direction", -1))
    session.commit()
    return redirect(url_for("plans.workout_detail",
                            workout_id=wset.exercise.workout.id))
