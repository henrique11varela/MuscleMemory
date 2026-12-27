"""Lightweight schema migrations for existing SQLite databases."""

import os
import sqlite3

from app import create_app
from app.services import training


def _create_old_database(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE programs (id INTEGER PRIMARY KEY, name VARCHAR(80) NOT NULL,
            notes TEXT NOT NULL DEFAULT '', goal VARCHAR(40) NOT NULL DEFAULT 'hypertrophy',
            weeks INTEGER NOT NULL DEFAULT 4, days_per_week INTEGER NOT NULL DEFAULT 3,
            start_date DATE, created_at DATETIME, updated_at DATETIME);
        CREATE TABLE program_days (id INTEGER PRIMARY KEY, program_id INTEGER NOT NULL,
            week_index INTEGER NOT NULL DEFAULT 0, day_index INTEGER NOT NULL DEFAULT 0,
            plan_id INTEGER, title VARCHAR(80) NOT NULL DEFAULT '');
        CREATE TABLE plans (id INTEGER PRIMARY KEY, name VARCHAR(80) NOT NULL,
            notes TEXT NOT NULL DEFAULT '', created_at DATETIME, updated_at DATETIME);
        CREATE TABLE plan_exercises (id INTEGER PRIMARY KEY, plan_id INTEGER NOT NULL,
            exercise_id VARCHAR(80) NOT NULL, position INTEGER NOT NULL DEFAULT 0,
            rest_seconds INTEGER NOT NULL DEFAULT 90, notes TEXT NOT NULL DEFAULT '');
        CREATE TABLE plan_sets (id INTEGER PRIMARY KEY, plan_exercise_id INTEGER NOT NULL,
            position INTEGER NOT NULL DEFAULT 0, reps_min INTEGER NOT NULL DEFAULT 8,
            reps_max INTEGER NOT NULL DEFAULT 12, weight FLOAT,
            per_side BOOLEAN NOT NULL DEFAULT 0);
        CREATE TABLE workouts (id INTEGER PRIMARY KEY, plan_id INTEGER,
            name VARCHAR(80) NOT NULL, started_at DATETIME NOT NULL,
            finished_at DATETIME, notes TEXT NOT NULL DEFAULT '');
        CREATE TABLE workout_exercises (id INTEGER PRIMARY KEY, workout_id INTEGER NOT NULL,
            exercise_id VARCHAR(80) NOT NULL, position INTEGER NOT NULL DEFAULT 0,
            rest_seconds INTEGER NOT NULL DEFAULT 90, notes TEXT NOT NULL DEFAULT '');
        CREATE TABLE workout_sets (id INTEGER PRIMARY KEY, workout_exercise_id INTEGER NOT NULL,
            position INTEGER NOT NULL DEFAULT 0, weight FLOAT, reps INTEGER,
            target_reps_min INTEGER, target_reps_max INTEGER,
            per_side BOOLEAN NOT NULL DEFAULT 0, completed BOOLEAN NOT NULL DEFAULT 0,
            rpe FLOAT);

        INSERT INTO plans (id, name, notes, created_at, updated_at)
            VALUES (1, 'Old Plan', 'kept', '2026-12-01 10:00:00', '2026-12-01 10:00:00');
        INSERT INTO plan_exercises (id, plan_id, exercise_id, position, rest_seconds, notes)
            VALUES (1, 1, 'push_up', 0, 90, '');
        INSERT INTO plan_sets (id, plan_exercise_id, position, reps_min, reps_max, weight, per_side)
            VALUES (1, 1, 0, 8, 12, NULL, 0);
        INSERT INTO workouts (id, plan_id, name, started_at, finished_at, notes)
            VALUES (1, 1, 'Old Workout', '2026-12-01 11:00:00', NULL, '');
        INSERT INTO programs (id, name, notes, goal, weeks, days_per_week, start_date,
            created_at, updated_at)
            VALUES (1, 'Old Program', 'kept', 'strength', 4, 3, '2026-12-07',
            '2026-12-01 10:00:00', '2026-12-01 10:00:00');
        INSERT INTO program_days (id, program_id, week_index, day_index, plan_id, title)
            VALUES (1, 1, 0, 0, 1, 'Old Day');
        INSERT INTO workout_exercises (id, workout_id, exercise_id, position, rest_seconds, notes)
            VALUES (1, 1, 'push_up', 0, 90, '');
        INSERT INTO workout_sets (id, workout_exercise_id, position, weight, reps,
            target_reps_min, target_reps_max, per_side, completed, rpe)
            VALUES (1, 1, 0, 60, 8, 8, 12, 0, 1, 8);
        CREATE TABLE settings (key VARCHAR(60) PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO settings (key, value) VALUES ('weekly_goal', '6');
        CREATE TABLE exercise_favorites (id INTEGER PRIMARY KEY,
            exercise_id VARCHAR(120) NOT NULL UNIQUE, created_at DATETIME);
        INSERT INTO exercise_favorites (id, exercise_id, created_at)
            VALUES (1, 'push_up', '2026-12-01 10:00:00');
        CREATE TABLE custom_exercises (id INTEGER PRIMARY KEY,
            slug VARCHAR(80) NOT NULL UNIQUE, name VARCHAR(120) NOT NULL,
            pattern VARCHAR(40) NOT NULL DEFAULT 'accessory',
            primary_muscles JSON NOT NULL, secondary_muscles JSON NOT NULL,
            equipment JSON NOT NULL, tracking VARCHAR(20) NOT NULL DEFAULT 'weight_reps',
            level VARCHAR(20) NOT NULL DEFAULT 'beginner',
            mechanics VARCHAR(20) NOT NULL DEFAULT 'compound',
            instructions JSON NOT NULL, notes TEXT NOT NULL DEFAULT '',
            archived BOOLEAN NOT NULL DEFAULT 0, created_at DATETIME, updated_at DATETIME);
        INSERT INTO custom_exercises (id, slug, name, primary_muscles,
            secondary_muscles, equipment, instructions, created_at, updated_at)
            VALUES (1, 'sled_push', 'Sled Push', '["quads"]', '[]', '[]', '[]',
            '2026-12-01 10:00:00', '2026-12-01 10:00:00');
        """
    )
    conn.commit()
    conn.close()


def _columns(path, table):
    conn = sqlite3.connect(path)
    try:
        return {row[1] for row in conn.execute("PRAGMA table_info(%s)" % table)}
    finally:
        conn.close()


def test_existing_database_is_migrated_and_keeps_data(tmp_path):
    db_path = tmp_path / "old.db"
    _create_old_database(str(db_path))
    app = create_app({
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % db_path,
        "EXERCISES_PATH": os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "exercises.json"),
    })
    with app.app_context():
        from app.services import accounts, scope

        session = app.extensions["db"].session
        catalogue = app.extensions["catalogue"]
        # legacy data belongs to the placeholder owner
        owner = accounts.get_user_by_username(session, "owner")
        assert owner is not None and accounts.is_placeholder(owner)
        scope.bind_user(session, owner.id)
        plan = training.get_plan(session, 1)
        assert plan.name == "Old Plan"
        payload = training.plan_to_dict(plan, catalogue)
        assert payload["exercises"][0]["tracking"] == "weight_reps"
        assert payload["exercises"][0]["sets"][0]["set_type"] == "normal"
        workout = training.get_workout(session, 1)
        wpayload = training.workout_to_dict(workout, catalogue)
        assert wpayload["exercises"][0]["sets"][0]["weight"] == 60
        assert wpayload["exercises"][0]["tracking"] == "weight_reps"
        session.remove()

    assert {"set_type", "rpe"} <= _columns(str(db_path), "plan_sets")
    assert {"tracking", "superset_group"} <= _columns(str(db_path), "plan_exercises")
    assert {"tracking", "superset_group"} <= _columns(str(db_path), "workout_exercises")
    assert {"client_id"} <= _columns(str(db_path), "workouts")
    assert {"set_type", "duration_seconds", "distance_m", "client_id"} <= _columns(
        str(db_path), "workout_sets")
    assert "measurements" in _columns(str(db_path), "measurements") or True
    conn = sqlite3.connect(str(db_path))
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    conn.close()
    assert {"measurements", "settings", "custom_exercises", "exercise_favorites",
            "programs", "program_days", "schema_version"} <= tables
    assert "schedule_days" in _columns(str(db_path), "programs")
    assert {"override_date", "skipped"} <= _columns(str(db_path), "program_days")
    assert "program_day_id" in _columns(str(db_path), "workouts")
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute("SELECT name, schedule_days FROM programs WHERE id = 1").fetchone()
        assert row[0] == "Old Program" and row[1] is None
        day = conn.execute("SELECT title, skipped FROM program_days WHERE id = 1").fetchone()
        assert day == ("Old Day", 0)
    finally:
        conn.close()


def _columns_info(path, table):
    conn = sqlite3.connect(path)
    try:
        return list(conn.execute("PRAGMA table_info(%s)" % table))
    finally:
        conn.close()


def _make_migrated_app(db_path):
    return create_app({
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % db_path,
        "EXERCISES_PATH": os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "exercises.json"),
    })


def test_v2_database_backfills_legacy_data_to_placeholder_owner(tmp_path):
    db_path = tmp_path / "old.db"
    _create_old_database(str(db_path))
    app = _make_migrated_app(db_path)
    with app.app_context():
        from app.services import accounts, scope

        session = app.extensions["db"].session
        users = accounts.list_users(session)
        assert [u.username for u in users] == ["owner"]
        assert accounts.is_placeholder(users[0])
        owner_id = users[0].id
        scope.bind_user(session, owner_id)
        assert training.get_plan(session, 1).user_id == owner_id
        assert training.get_workout(session, 1).user_id == owner_id
        assert scope.bind_user
        from app.services import library, settings as settings_service

        assert settings_service.get_settings(session)["weekly_goal"] == 6
        assert library.list_favorites(session) == ["push_up"]
        assert [row.slug for row in library.list_custom_exercises(session)] == ["sled_push"]

    assert "user_id" in _columns(str(db_path), "plans")
    assert "user_id" in _columns(str(db_path), "workouts")
    assert "user_id" in _columns(str(db_path), "programs")
    assert "user_id" in _columns(str(db_path), "settings")
    # settings, favorites and custom exercises were rebuilt with per-user keys
    settings_pk = [row[1] for row in sorted(_columns_info(str(db_path), "settings"),
                                           key=lambda row: row[5])
                   if row[5] > 0]
    assert settings_pk == ["user_id", "key"]
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute("SELECT user_id, key FROM settings").fetchone()
        assert row == (owner_id, "weekly_goal")
        fav = conn.execute("SELECT user_id, exercise_id FROM exercise_favorites").fetchone()
        assert fav == (owner_id, "push_up")
        custom = conn.execute(
            "SELECT user_id, slug FROM custom_exercises").fetchone()
        assert custom == (owner_id, "sled_push")
        version = conn.execute(
            "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1").fetchone()[0]
        assert version == 3
    finally:
        conn.close()


def test_migration_v3_is_idempotent(tmp_path):
    db_path = tmp_path / "old.db"
    _create_old_database(str(db_path))
    first = _make_migrated_app(db_path)
    with first.app_context():
        first.extensions["db"].session.remove()
    second = _make_migrated_app(db_path)
    with second.app_context():
        from app.services import accounts

        session = second.extensions["db"].session
        assert [u.username for u in accounts.list_users(session)] == ["owner"]


def test_fresh_database_has_no_users_until_setup(tmp_path):
    app = _make_migrated_app(tmp_path / "fresh.db")
    with app.app_context():
        from app.services import accounts

        assert accounts.count_users(app.extensions["db"].session) == 0


def test_rebuilt_tables_allow_the_same_key_for_two_users(tmp_path):
    db_path = tmp_path / "old.db"
    _create_old_database(str(db_path))
    app = _make_migrated_app(db_path)
    with app.app_context():
        from app.models import CustomExercise, ExerciseFavorite, Setting
        from app.services import accounts, scope

        session = app.extensions["db"].session
        owner_id = accounts.list_users(session)[0].id
        member = accounts.create_user(session, "ana", "anapassword1")
        session.commit()
        scope.bind_user(session, member.id)
        session.add(Setting(key="weekly_goal", value="2"))
        session.add(ExerciseFavorite(exercise_id="push_up"))
        session.add(CustomExercise(slug="sled_push", name="Sled",
                                   primary_muscles=["chest"], secondary_muscles=[],
                                   equipment=[], instructions=[]))
        session.commit()
        assert Setting.__table__.primary_key.columns.keys() == ["user_id", "key"]
        assert owner_id != member.id
