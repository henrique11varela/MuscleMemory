"""JSON API for plans, workouts, sets and exercise history."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..services import library, progress, training
from ..services.training import (
    UNSET,
    ConflictError,
    NotFoundError,
    TrainingError,
    ValidationError,
)

api_training = Blueprint("api_training", __name__)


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


@api_training.errorhandler(TrainingError)
def handle_error(error):
    session = current_app.extensions["db"].session
    session.rollback()
    payload = {"error": error.message}
    if isinstance(error, ConflictError) and error.active_id is not None:
        payload["active_id"] = error.active_id
    return jsonify(payload), error.status


# --------------------------------------------------------------------------- #
# plans


@api_training.get("/plans")
def list_plans():
    session = _session()
    plans = training.list_plans(session)
    return jsonify({"plans": [training.plan_to_dict(p, _catalogue()) for p in plans]})


@api_training.post("/plans")
def create_plan():
    session = _session()
    body = _body()
    plan = training.create_plan(session, body.get("name"), body.get("notes", ""))
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue())), 201


@api_training.get("/plans/<int:plan_id>")
def get_plan(plan_id):
    session = _session()
    plan = training.get_plan(session, plan_id)
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.patch("/plans/<int:plan_id>")
def update_plan(plan_id):
    session = _session()
    body = _body()
    plan = training.update_plan(
        session, plan_id,
        name=body.get("name", UNSET) if "name" in body else UNSET,
        notes=body.get("notes", UNSET) if "notes" in body else UNSET,
    )
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.delete("/plans/<int:plan_id>")
def delete_plan(plan_id):
    session = _session()
    training.delete_plan(session, plan_id)
    session.commit()
    return "", 204


@api_training.post("/plans/<int:plan_id>/duplicate")
def duplicate_plan(plan_id):
    session = _session()
    copy = training.duplicate_plan(session, plan_id)
    session.commit()
    return jsonify(training.plan_to_dict(copy, _catalogue())), 201


@api_training.post("/plans/<int:plan_id>/exercises")
def add_plan_exercise(plan_id):
    session = _session()
    body = _body()
    training.add_plan_exercise(
        session, plan_id,
        body.get("exercise_id"),
        _catalogue(),
        sets=body.get("sets"),
        rest_seconds=body.get("rest_seconds", 90),
        notes=body.get("notes", ""),
        goal=body.get("goal", "hypertrophy"),
    )
    session.commit()
    plan = training.get_plan(session, plan_id)
    return jsonify(training.plan_to_dict(plan, _catalogue())), 201


@api_training.patch("/plan-exercises/<int:plan_exercise_id>")
def update_plan_exercise(plan_exercise_id):
    session = _session()
    body = _body()
    exercise = training.update_plan_exercise(
        session, plan_exercise_id,
        rest_seconds=body.get("rest_seconds", UNSET) if "rest_seconds" in body else UNSET,
        notes=body.get("notes", UNSET) if "notes" in body else UNSET,
        superset_group=body.get("superset_group", UNSET)
        if "superset_group" in body else UNSET,
    )
    session.commit()
    return jsonify(training.plan_to_dict(exercise.plan, _catalogue()))


@api_training.post("/plan-exercises/<int:plan_exercise_id>/duplicate")
def duplicate_plan_exercise(plan_exercise_id):
    session = _session()
    copy = training.duplicate_plan_exercise(session, plan_exercise_id)
    session.commit()
    return jsonify(training.plan_to_dict(copy.plan, _catalogue())), 201


@api_training.post("/plan-exercises/<int:plan_exercise_id>/superset")
def superset_plan_exercise(plan_exercise_id):
    session = _session()
    exercise = session.get(training.PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    body = _body(required=False)
    plan = training.superset_action(session, exercise, body.get("action", "toggle"))
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.post("/plan-exercises/<int:plan_exercise_id>/superset/move")
def move_plan_superset(plan_exercise_id):
    session = _session()
    exercise = session.get(training.PlanExercise, plan_exercise_id)
    if exercise is None:
        raise NotFoundError("plan exercise not found")
    body = _body(required=False)
    plan = training.move_superset_group(
        session, exercise, body.get("direction", -1))
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.delete("/plan-exercises/<int:plan_exercise_id>")
def delete_plan_exercise(plan_exercise_id):
    session = _session()
    plan = training.remove_plan_exercise(session, plan_exercise_id)
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.post("/plans/<int:plan_id>/exercises/reorder")
def reorder_plan_exercises(plan_id):
    session = _session()
    body = _body()
    plan = training.reorder_plan_exercises(session, plan_id, body.get("order"))
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


@api_training.post("/plan-exercises/<int:plan_exercise_id>/sets")
def add_plan_set(plan_exercise_id):
    session = _session()
    body = _body()
    pset = training.add_plan_set(
        session, plan_exercise_id,
        reps_min=body.get("reps_min"),
        reps_max=body.get("reps_max", body.get("reps_min")),
        weight=body.get("weight"),
        per_side=body.get("per_side", False),
        set_type=body.get("set_type", "normal"),
        rpe=body.get("rpe"),
    )
    session.commit()
    return jsonify(training.plan_to_dict(pset.exercise.plan, _catalogue()))


@api_training.post("/plan-sets/<int:set_id>/copy")
def copy_plan_set(set_id):
    session = _session()
    body = _body()
    if "target_exercise_id" not in body:
        raise ValidationError("target_exercise_id is required")
    copy = training.copy_plan_set(session, set_id, body.get("target_exercise_id"))
    session.commit()
    return jsonify(training.plan_to_dict(copy.exercise.plan, _catalogue()))


@api_training.patch("/plan-sets/<int:set_id>")
def update_plan_set(set_id):
    session = _session()
    body = _body()
    pset = training.update_plan_set(
        session, set_id,
        reps_min=body.get("reps_min", UNSET) if "reps_min" in body else UNSET,
        reps_max=body.get("reps_max", UNSET) if "reps_max" in body else UNSET,
        weight=body.get("weight", UNSET) if "weight" in body else UNSET,
        per_side=body.get("per_side", UNSET) if "per_side" in body else UNSET,
        set_type=body.get("set_type", UNSET) if "set_type" in body else UNSET,
        rpe=body.get("rpe", UNSET) if "rpe" in body else UNSET,
    )
    session.commit()
    return jsonify(training.plan_to_dict(pset.exercise.plan, _catalogue()))


@api_training.delete("/plan-sets/<int:set_id>")
def delete_plan_set(set_id):
    session = _session()
    plan = training.delete_plan_set(session, set_id)
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue()))


# --------------------------------------------------------------------------- #
# workouts


@api_training.get("/workouts")
def list_workouts():
    session = _session()
    workouts = training.list_workouts(
        session, query=request.args.get("q", "").strip() or None,
        plan_id=request.args.get("plan_id") or None,
        start_date=request.args.get("from") or None,
        end_date=request.args.get("to") or None,
        catalogue=_catalogue())
    active = training.active_workout(session)
    return jsonify({
        "count": len(workouts),
        "active": training.workout_to_dict(active, _catalogue()) if active else None,
        "workouts": [training.workout_to_dict(w, _catalogue()) for w in workouts],
    })


@api_training.post("/workouts")
def start_workout():
    session = _session()
    body = _body(required=False)
    workout = training.start_workout(
        session, _catalogue(), plan_id=body.get("plan_id"), name=body.get("name"),
        client_id=body.get("client_id"), program_day_id=body.get("program_day_id"))
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue())), 201


@api_training.get("/workouts/<int:workout_id>")
def get_workout(workout_id):
    session = _session()
    workout = training.get_workout(session, workout_id)
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.patch("/workouts/<int:workout_id>")
def update_workout(workout_id):
    session = _session()
    body = _body()
    workout = training.update_workout(
        session, workout_id,
        name=body.get("name", UNSET) if "name" in body else UNSET,
        notes=body.get("notes", UNSET) if "notes" in body else UNSET,
        started_at=body.get("started_at", UNSET) if "started_at" in body else UNSET,
        finished_at=body.get("finished_at", UNSET) if "finished_at" in body else UNSET,
    )
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.delete("/workouts/<int:workout_id>")
def delete_workout(workout_id):
    session = _session()
    training.delete_workout(session, workout_id)
    session.commit()
    return "", 204


@api_training.post("/workouts/<int:workout_id>/finish")
def finish_workout(workout_id):
    session = _session()
    workout = training.finish_workout(session, workout_id)
    session.commit()
    payload = training.workout_to_dict(workout, _catalogue())
    payload["new_prs"] = progress.workout_prs(session, workout.id)
    return jsonify(payload)


@api_training.post("/workouts/<int:workout_id>/exercises")
def add_workout_exercise(workout_id):
    session = _session()
    body = _body()
    training.add_workout_exercise(
        session, workout_id,
        body.get("exercise_id"),
        _catalogue(),
        sets=body.get("sets"),
        rest_seconds=body.get("rest_seconds", 90),
        notes=body.get("notes", ""),
        goal=body.get("goal", "hypertrophy"),
    )
    session.commit()
    workout = training.get_workout(session, workout_id)
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.patch("/workout-exercises/<int:workout_exercise_id>")
def update_workout_exercise(workout_exercise_id):
    session = _session()
    body = _body()
    exercise = training.update_workout_exercise(
        session, workout_exercise_id,
        rest_seconds=body.get("rest_seconds", UNSET) if "rest_seconds" in body else UNSET,
        notes=body.get("notes", UNSET) if "notes" in body else UNSET,
        superset_group=body.get("superset_group", UNSET)
        if "superset_group" in body else UNSET,
    )
    session.commit()
    return jsonify(training.workout_to_dict(exercise.workout, _catalogue()))


@api_training.post("/workout-exercises/<int:workout_exercise_id>/replace")
def replace_workout_exercise(workout_exercise_id):
    session = _session()
    body = _body()
    exercise = training.replace_workout_exercise(
        session, workout_exercise_id, body.get("exercise_id"), _catalogue())
    session.commit()
    return jsonify(training.workout_to_dict(exercise.workout, _catalogue()))


@api_training.delete("/workout-exercises/<int:workout_exercise_id>")
def delete_workout_exercise(workout_exercise_id):
    session = _session()
    workout = training.remove_workout_exercise(session, workout_exercise_id)
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.post("/workout-exercises/<int:workout_exercise_id>/duplicate")
def duplicate_workout_exercise(workout_exercise_id):
    session = _session()
    copy = training.duplicate_workout_exercise(session, workout_exercise_id)
    session.commit()
    return jsonify(training.workout_to_dict(copy.workout, _catalogue())), 201


@api_training.post("/workout-exercises/<int:workout_exercise_id>/superset")
def superset_workout_exercise(workout_exercise_id):
    session = _session()
    exercise = session.get(training.WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    body = _body(required=False)
    workout = training.superset_action(session, exercise, body.get("action", "toggle"))
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.post("/workout-exercises/<int:workout_exercise_id>/superset/move")
def move_workout_superset(workout_exercise_id):
    session = _session()
    exercise = session.get(training.WorkoutExercise, workout_exercise_id)
    if exercise is None:
        raise NotFoundError("workout exercise not found")
    body = _body(required=False)
    workout = training.move_superset_group(
        session, exercise, body.get("direction", -1))
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.post("/workouts/<int:workout_id>/exercises/reorder")
def reorder_workout_exercises(workout_id):
    session = _session()
    body = _body()
    workout = training.reorder_workout_exercises(session, workout_id, body.get("order"))
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.post("/workout-exercises/<int:workout_exercise_id>/sets")
def add_workout_set(workout_exercise_id):
    session = _session()
    body = _body(required=False)
    wset = training.add_workout_set(
        session, workout_exercise_id,
        weight=body.get("weight"),
        reps=body.get("reps"),
        completed=body.get("completed", False),
        rpe=body.get("rpe"),
        duration_seconds=body.get("duration_seconds"),
        distance_m=body.get("distance_m"),
        set_type=body.get("set_type", "normal"),
        client_id=body.get("client_id"),
    )
    session.commit()
    return jsonify(training.workout_to_dict(wset.exercise.workout, _catalogue()))


@api_training.patch("/workout-sets/<int:set_id>")
def update_workout_set(set_id):
    session = _session()
    body = _body()
    wset = training.update_workout_set(
        session, set_id,
        weight=body.get("weight", UNSET) if "weight" in body else UNSET,
        reps=body.get("reps", UNSET) if "reps" in body else UNSET,
        completed=body.get("completed", UNSET) if "completed" in body else UNSET,
        rpe=body.get("rpe", UNSET) if "rpe" in body else UNSET,
        duration_seconds=body.get("duration_seconds", UNSET)
        if "duration_seconds" in body else UNSET,
        distance_m=body.get("distance_m", UNSET) if "distance_m" in body else UNSET,
        set_type=body.get("set_type", UNSET) if "set_type" in body else UNSET,
    )
    session.commit()
    return jsonify(training.workout_to_dict(wset.exercise.workout, _catalogue()))


@api_training.delete("/workout-sets/<int:set_id>")
def delete_workout_set(set_id):
    session = _session()
    workout = training.delete_workout_set(session, set_id)
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue()))


@api_training.post("/workout-sets/<int:set_id>/duplicate")
def duplicate_workout_set(set_id):
    session = _session()
    wset = training.duplicate_workout_set(session, set_id)
    session.commit()
    return jsonify(training.workout_to_dict(wset.exercise.workout, _catalogue()))


@api_training.post("/workout-sets/<int:set_id>/copy")
def copy_workout_set(set_id):
    session = _session()
    body = _body()
    if "target_exercise_id" not in body:
        raise ValidationError("target_exercise_id is required")
    copy = training.copy_workout_set(session, set_id, body.get("target_exercise_id"))
    session.commit()
    return jsonify(training.workout_to_dict(copy.exercise.workout, _catalogue()))


@api_training.post("/workout-sets/<int:set_id>/move")
def move_workout_set(set_id):
    session = _session()
    body = _body(required=False)
    wset = training.move_workout_set(session, set_id, body.get("direction", -1))
    session.commit()
    return jsonify(training.workout_to_dict(wset.exercise.workout, _catalogue()))


@api_training.post("/workouts/<int:workout_id>/repeat")
def repeat_workout(workout_id):
    session = _session()
    workout = training.repeat_workout(session, _catalogue(), workout_id)
    session.commit()
    return jsonify(training.workout_to_dict(workout, _catalogue())), 201


@api_training.post("/workouts/<int:workout_id>/save-as-plan")
def save_workout_as_plan(workout_id):
    session = _session()
    body = _body(required=False)
    plan = training.save_workout_as_plan(
        session, workout_id, name=body.get("name"), catalogue=_catalogue())
    session.commit()
    return jsonify(training.plan_to_dict(plan, _catalogue())), 201


@api_training.get("/exercises/<exercise_id>/history")
def exercise_history(exercise_id):
    session = _session()
    if library.get_library_exercise(session, _catalogue(), exercise_id) is None:
        raise NotFoundError("exercise not found")
    return jsonify(training.exercise_history(session, exercise_id))
