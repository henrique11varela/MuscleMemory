"""Per-user data scoping enforced at the SQLAlchemy session level.

Every owned table (see `Owned` in `app/py`) is automatically filtered to
the bound user, and new rows are stamped with that user on flush. A session with
no bound user fails closed instead of seeing every account's data.
"""

from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import event
from sqlalchemy.orm import Session, with_loader_criteria
from sqlalchemy.sql import Delete, Select, Update
from sqlalchemy.sql.selectable import Alias, Join, TableClause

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

SCOPE_KEY = "user_id"
BYPASS_KEY = "scope_bypass"

OWNED_TABLES = frozenset({
    "plans", "plan_exercises", "plan_sets",
    "workouts", "workout_exercises", "workout_sets",
    "programs", "program_days",
    "custom_exercises", "exercise_favorites", "measurements", "settings",
})


class ScopeError(RuntimeError):
    """An owned table was used without a bound user."""


def bind_user(session, user_id):
    """Bind the session to a user for the rest of its life."""
    session.info[SCOPE_KEY] = int(user_id)


def current_user_id(session):
    uid = session.info.get(SCOPE_KEY)
    if uid is None:
        raise ScopeError("database session has no user bound")
    return int(uid)


def clear_user(session):
    session.info.pop(SCOPE_KEY, None)


@contextmanager
def system_access(session):
    """Temporarily lift per-user scoping for trusted internal operations."""
    previous = session.info.pop(SCOPE_KEY, None)
    session.info[BYPASS_KEY] = True
    try:
        yield session
    finally:
        session.info.pop(BYPASS_KEY, None)
        if previous is not None:
            session.info[SCOPE_KEY] = previous


def _criteria(uid):
    return (
        with_loader_criteria(Plan, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(Workout, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(Program, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(CustomExercise, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(ExerciseFavorite, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(Measurement, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(Setting, lambda cls: cls.user_id == uid,
                             include_aliases=True),
        with_loader_criteria(
            PlanExercise,
            lambda cls: cls.plan.has(Plan.user_id == uid),
            include_aliases=True),
        with_loader_criteria(
            PlanSet,
            lambda cls: cls.exercise.has(
                PlanExercise.plan.has(Plan.user_id == uid)),
            include_aliases=True),
        with_loader_criteria(
            WorkoutExercise,
            lambda cls: cls.workout.has(Workout.user_id == uid),
            include_aliases=True),
        with_loader_criteria(
            WorkoutSet,
            lambda cls: cls.exercise.has(
                WorkoutExercise.workout.has(Workout.user_id == uid)),
            include_aliases=True),
        with_loader_criteria(
            ProgramDay,
            lambda cls: cls.program.has(Program.user_id == uid),
            include_aliases=True),
    )


def _collect_tables(source, names):
    if isinstance(source, Join):
        _collect_tables(source.left, names)
        _collect_tables(source.right, names)
    elif isinstance(source, Alias):
        _collect_tables(source.element, names)
    elif isinstance(source, TableClause):
        names.add(source.name)
    elif hasattr(source, "element"):  # CTE and similar wrappers
        _collect_tables(source.element, names)


def _statement_tables(statement):
    names = set()
    if isinstance(statement, Select):
        for from_ in statement.get_final_froms():
            _collect_tables(from_, names)
    table = getattr(statement, "table", None)
    if table is not None:
        _collect_tables(table, names)
    return names


@event.listens_for(Session, "do_orm_execute")
def _scope_orm_execute(execute_state):
    statement = execute_state.statement
    if not isinstance(statement, (Select, Update, Delete)):
        return
    if execute_state.is_column_load or execute_state.is_relationship_load:
        return
    if not (_statement_tables(statement) & OWNED_TABLES):
        return
    if execute_state.session.info.get(BYPASS_KEY):
        return
    uid = execute_state.session.info.get(SCOPE_KEY)
    if uid is None:
        raise ScopeError(
            "database session has no user bound; refusing unscoped access")
    execute_state.statement = statement.options(*_criteria(uid))


@event.listens_for(Session, "before_flush")
def _stamp_owner(session, flush_context, instances):
    if session.info.get(BYPASS_KEY):
        return
    uid = session.info.get(SCOPE_KEY)
    for obj in list(session.new) + list(session.dirty):
        if not getattr(type(obj), "__owned__", False):
            continue
        current = getattr(obj, "user_id", None)
        if current is None:
            if uid is None:
                raise ScopeError(
                    "database session has no user bound; refusing to create unowned rows")
            obj.user_id = uid
        elif uid is not None and int(current) != int(uid):
            raise ScopeError("cannot write rows owned by another user")
