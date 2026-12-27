"""Tiny idempotent SQLite schema migrations (add missing columns/tables)."""

from __future__ import annotations

from sqlalchemy import inspect, text

SCHEMA_VERSION = 3

# table -> [(column, DDL type/default)]
COLUMN_MIGRATIONS = {
    "plan_exercises": [
        ("tracking", "VARCHAR(20) NOT NULL DEFAULT 'weight_reps'"),
        ("superset_group", "INTEGER"),
    ],
    "plan_sets": [
        ("set_type", "VARCHAR(20) NOT NULL DEFAULT 'normal'"),
        ("rpe", "FLOAT"),
    ],
    "workouts": [
        ("client_id", "VARCHAR(64)"),
        ("program_day_id", "INTEGER"),
    ],
    "programs": [
        ("schedule_days", "TEXT"),
    ],
    "program_days": [
        ("override_date", "DATE"),
        ("skipped", "BOOLEAN NOT NULL DEFAULT 0"),
    ],
    "workout_exercises": [
        ("tracking", "VARCHAR(20) NOT NULL DEFAULT 'weight_reps'"),
        ("superset_group", "INTEGER"),
    ],
    "workout_sets": [
        ("set_type", "VARCHAR(20) NOT NULL DEFAULT 'normal'"),
        ("duration_seconds", "INTEGER"),
        ("distance_m", "FLOAT"),
        ("client_id", "VARCHAR(64)"),
    ],
}

# v3: owner column for user-owned tables (rebuilt tables keep per-user keys)
OWNED_PARENT_TABLES = (
    "plans", "workouts", "programs", "custom_exercises", "exercise_favorites",
    "measurements", "settings",
)

SETTINGS_DDL = """
CREATE TABLE settings_new (
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    key VARCHAR(60) NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (user_id, key)
)
"""

FAVORITES_DDL = """
CREATE TABLE exercise_favorites_new (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    exercise_id VARCHAR(120) NOT NULL,
    created_at DATETIME,
    CONSTRAINT uq_favorite_user_exercise UNIQUE (user_id, exercise_id)
)
"""

CUSTOM_EXERCISES_DDL = """
CREATE TABLE custom_exercises_new (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    slug VARCHAR(80) NOT NULL,
    name VARCHAR(120) NOT NULL,
    pattern VARCHAR(40) NOT NULL DEFAULT 'accessory',
    primary_muscles JSON NOT NULL,
    secondary_muscles JSON NOT NULL,
    equipment JSON NOT NULL,
    tracking VARCHAR(20) NOT NULL DEFAULT 'weight_reps',
    level VARCHAR(20) NOT NULL DEFAULT 'beginner',
    mechanics VARCHAR(20) NOT NULL DEFAULT 'compound',
    instructions JSON NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    archived BOOLEAN NOT NULL DEFAULT 0,
    created_at DATETIME,
    updated_at DATETIME,
    CONSTRAINT uq_custom_user_slug UNIQUE (user_id, slug)
)
"""


def _columns(conn, table):
    return {row[1] for row in conn.execute(text('PRAGMA table_info("%s")' % table))}


def _rebuild(conn, table, create_sql, copy_columns, copy_selects):
    conn.execute(text("DROP TABLE IF EXISTS %s_new" % table))
    conn.execute(text(create_sql))
    columns = ", ".join(copy_columns)
    selects = ", ".join(copy_selects)
    conn.execute(text(
        "INSERT INTO %s_new (%s) SELECT %s FROM %s"
        % (table, columns, selects, table)))
    conn.execute(text("DROP TABLE %s" % table))
    conn.execute(text("ALTER TABLE %s_new RENAME TO %s" % (table, table)))


def _migrate_v3(conn):
    # legacy rows need an owner first: a placeholder account /setup then claims
    user_count = conn.execute(text("SELECT COUNT(*) FROM users")).scalar() or 0
    owned_rows = 0
    for table in OWNED_PARENT_TABLES:
        owned_rows += conn.execute(text("SELECT COUNT(*) FROM %s" % table)).scalar() or 0
    if owned_rows and not user_count:
        from .services.accounts import PLACEHOLDER_HASH

        conn.execute(
            text("INSERT INTO users (username, password_hash, is_admin, created_at) "
                 "VALUES (:username, :password_hash, 1, CURRENT_TIMESTAMP)"),
            {"username": "owner", "password_hash": PLACEHOLDER_HASH})

    # rebuild tables whose keys became per-user
    if "user_id" not in _columns(conn, "settings"):
        _rebuild(conn, "settings", SETTINGS_DDL,
                 ["user_id", "key", "value"],
                 ["1", "key", "value"])
    if "user_id" not in _columns(conn, "exercise_favorites"):
        _rebuild(conn, "exercise_favorites", FAVORITES_DDL,
                 ["id", "user_id", "exercise_id", "created_at"],
                 ["id", "1", "exercise_id", "created_at"])
    if "user_id" not in _columns(conn, "custom_exercises"):
        _rebuild(conn, "custom_exercises", CUSTOM_EXERCISES_DDL,
                 ["id", "user_id", "slug", "name", "pattern", "primary_muscles",
                  "secondary_muscles", "equipment", "tracking", "level",
                  "mechanics", "instructions", "notes", "archived",
                  "created_at", "updated_at"],
                 ["id", "1", "slug", "name", "pattern", "primary_muscles",
                  "secondary_muscles", "equipment", "tracking", "level",
                  "mechanics", "instructions", "notes", "archived",
                  "created_at", "updated_at"])

    for table in ("plans", "workouts", "programs", "measurements"):
        if "user_id" not in _columns(conn, table):
            conn.execute(text(
                'ALTER TABLE "%s" ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1'
                % table))

    for table in OWNED_PARENT_TABLES:
        conn.execute(text(
            'CREATE INDEX IF NOT EXISTS "ix_%s_user_id" ON "%s" (user_id)'
            % (table, table)))


def apply_migrations(engine):
    """Add any missing columns to existing tables; new tables come from create_all."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, columns in COLUMN_MIGRATIONS.items():
            if table not in tables:
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            for name, ddl in columns:
                if name not in existing:
                    conn.execute(text(
                        'ALTER TABLE "%s" ADD COLUMN "%s" %s' % (table, name, ddl)))
        if "settings" in tables:
            _migrate_v3(conn)
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_version ("
            "version INTEGER NOT NULL, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP)"
        ))
        current = conn.execute(text(
            "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")).scalar()
        if current != SCHEMA_VERSION:
            conn.execute(text("INSERT INTO schema_version (version) VALUES (:v)"),
                         {"v": SCHEMA_VERSION})
