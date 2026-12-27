"""SQLAlchemy wiring: one engine and session factory per app."""

from __future__ import annotations

from flask import Flask
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, scoped_session, sessionmaker


class Base(DeclarativeBase):
    """Declarative base for the models added in M2 (sessions, sets)."""


class Registry:
    """Small container exposed as `app.extensions["db"]`."""

    def __init__(self, engine, session, base):
        self.engine = engine
        self.session = session
        self.base = base


def init_db(app: Flask) -> None:
    from . import models  # noqa: F401  (register tables on Base.metadata)

    url = app.config["DATABASE_URL"]
    engine = create_engine(url, future=True)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    session_factory = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    app.extensions["db"] = Registry(engine, scoped_session(session_factory), Base)
    Base.metadata.create_all(engine)

    from .migrations import apply_migrations

    apply_migrations(engine)
