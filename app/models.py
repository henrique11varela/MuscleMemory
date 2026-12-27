"""SQLAlchemy models for plans, workouts, sets, measurements, settings and programs."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from .db import Base


def utcnow():
    """Naive UTC timestamp (SQLite stores naive datetimes)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(40), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    is_admin = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Owned:
    """Mixin for rows owned by one account (automatically scoped by `scope`)."""

    __owned__ = True

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     nullable=False, index=True)


class Plan(Owned, Base):
    __tablename__ = "plans"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    notes = Column(Text, nullable=False, default="")
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    exercises = relationship(
        "PlanExercise",
        back_populates="plan",
        order_by="PlanExercise.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PlanExercise(Base):
    __tablename__ = "plan_exercises"

    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    exercise_id = Column(String(80), nullable=False)
    position = Column(Integer, nullable=False, default=0)
    rest_seconds = Column(Integer, nullable=False, default=90)
    notes = Column(Text, nullable=False, default="")
    tracking = Column(String(20), nullable=False, default="weight_reps")
    superset_group = Column(Integer, nullable=True)

    plan = relationship("Plan", back_populates="exercises")
    sets = relationship(
        "PlanSet",
        back_populates="exercise",
        order_by="PlanSet.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PlanSet(Base):
    __tablename__ = "plan_sets"

    id = Column(Integer, primary_key=True)
    plan_exercise_id = Column(
        Integer, ForeignKey("plan_exercises.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False, default=0)
    reps_min = Column(Integer, nullable=False, default=8)
    reps_max = Column(Integer, nullable=False, default=12)
    weight = Column(Float, nullable=True)
    per_side = Column(Boolean, nullable=False, default=False)
    set_type = Column(String(20), nullable=False, default="normal")
    rpe = Column(Float, nullable=True)

    exercise = relationship("PlanExercise", back_populates="sets")


class Workout(Owned, Base):
    __tablename__ = "workouts"

    id = Column(Integer, primary_key=True)
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(80), nullable=False)
    started_at = Column(DateTime, nullable=False, default=utcnow)
    finished_at = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=False, default="")
    client_id = Column(String(64), nullable=True, index=True)
    program_day_id = Column(Integer, ForeignKey("program_days.id", ondelete="SET NULL"),
                            nullable=True)

    exercises = relationship(
        "WorkoutExercise",
        back_populates="workout",
        order_by="WorkoutExercise.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class WorkoutExercise(Base):
    __tablename__ = "workout_exercises"

    id = Column(Integer, primary_key=True)
    workout_id = Column(
        Integer, ForeignKey("workouts.id", ondelete="CASCADE"), nullable=False)
    exercise_id = Column(String(80), nullable=False)
    position = Column(Integer, nullable=False, default=0)
    rest_seconds = Column(Integer, nullable=False, default=90)
    notes = Column(Text, nullable=False, default="")
    tracking = Column(String(20), nullable=False, default="weight_reps")
    superset_group = Column(Integer, nullable=True)

    workout = relationship("Workout", back_populates="exercises")
    sets = relationship(
        "WorkoutSet",
        back_populates="exercise",
        order_by="WorkoutSet.position",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class WorkoutSet(Base):
    __tablename__ = "workout_sets"

    id = Column(Integer, primary_key=True)
    workout_exercise_id = Column(
        Integer, ForeignKey("workout_exercises.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False, default=0)
    weight = Column(Float, nullable=True)
    reps = Column(Integer, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    distance_m = Column(Float, nullable=True)
    target_reps_min = Column(Integer, nullable=True)
    target_reps_max = Column(Integer, nullable=True)
    per_side = Column(Boolean, nullable=False, default=False)
    completed = Column(Boolean, nullable=False, default=False)
    rpe = Column(Float, nullable=True)
    set_type = Column(String(20), nullable=False, default="normal")
    client_id = Column(String(64), nullable=True, index=True)

    exercise = relationship("WorkoutExercise", back_populates="sets")


class CustomExercise(Owned, Base):
    __tablename__ = "custom_exercises"
    __table_args__ = (UniqueConstraint("user_id", "slug",
                                       name="uq_custom_user_slug"),)

    id = Column(Integer, primary_key=True)
    slug = Column(String(80), nullable=False)
    name = Column(String(120), nullable=False)
    pattern = Column(String(40), nullable=False, default="accessory")
    primary_muscles = Column(JSON, nullable=False, default=list)
    secondary_muscles = Column(JSON, nullable=False, default=list)
    equipment = Column(JSON, nullable=False, default=list)
    tracking = Column(String(20), nullable=False, default="weight_reps")
    level = Column(String(20), nullable=False, default="beginner")
    mechanics = Column(String(20), nullable=False, default="compound")
    instructions = Column(JSON, nullable=False, default=list)
    notes = Column(Text, nullable=False, default="")
    archived = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class ExerciseFavorite(Owned, Base):
    __tablename__ = "exercise_favorites"
    __table_args__ = (UniqueConstraint("user_id", "exercise_id",
                                       name="uq_favorite_user_exercise"),)

    id = Column(Integer, primary_key=True)
    exercise_id = Column(String(120), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Measurement(Owned, Base):
    __tablename__ = "measurements"

    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False)
    weight_kg = Column(Float, nullable=True)
    body_fat_pct = Column(Float, nullable=True)
    neck = Column(Float, nullable=True)
    shoulders = Column(Float, nullable=True)
    chest = Column(Float, nullable=True)
    waist = Column(Float, nullable=True)
    hips = Column(Float, nullable=True)
    biceps_l = Column(Float, nullable=True)
    biceps_r = Column(Float, nullable=True)
    forearms_l = Column(Float, nullable=True)
    forearms_r = Column(Float, nullable=True)
    thighs_l = Column(Float, nullable=True)
    thighs_r = Column(Float, nullable=True)
    calves_l = Column(Float, nullable=True)
    calves_r = Column(Float, nullable=True)
    note = Column(Text, nullable=False, default="")
    client_id = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    __owned__ = True

    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"),
                     primary_key=True)
    key = Column(String(60), primary_key=True)
    value = Column(Text, nullable=False)


class Program(Owned, Base):
    __tablename__ = "programs"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), nullable=False)
    notes = Column(Text, nullable=False, default="")
    goal = Column(String(40), nullable=False, default="hypertrophy")
    weeks = Column(Integer, nullable=False, default=4)
    days_per_week = Column(Integer, nullable=False, default=3)
    start_date = Column(Date, nullable=True)
    schedule_days = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    days = relationship(
        "ProgramDay",
        back_populates="program",
        order_by="ProgramDay.week_index, ProgramDay.day_index",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProgramDay(Base):
    __tablename__ = "program_days"
    __table_args__ = (UniqueConstraint("program_id", "week_index", "day_index",
                                       name="uq_program_day"),)

    id = Column(Integer, primary_key=True)
    program_id = Column(Integer, ForeignKey("programs.id", ondelete="CASCADE"),
                        nullable=False)
    week_index = Column(Integer, nullable=False, default=0)
    day_index = Column(Integer, nullable=False, default=0)
    plan_id = Column(Integer, ForeignKey("plans.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(80), nullable=False, default="")
    override_date = Column(Date, nullable=True)
    skipped = Column(Boolean, nullable=False, default=False)

    program = relationship("Program", back_populates="days")
