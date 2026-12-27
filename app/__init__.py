"""Application package: factory, config, database, services, routes."""

from __future__ import annotations

import os

from flask import Flask

from .config import Config
from .db import init_db
from .services import csrf, scope  # noqa: F401  (registers the per-user ORM guard)
from .services.catalogue import Catalogue


def create_app(config: dict | None = None) -> Flask:
    """Build the Flask app. Tests pass a config dict and get an isolated DB."""
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(Config)
    if config:
        app.config.update(config)

    if (not app.config.get("TESTING") and not app.config.get("DEBUG")
            and app.config.get("SECRET_KEY") == "dev-only-change-me"):
        raise RuntimeError(
            "SECRET_KEY must be set to a private value (or run with FLASK_DEBUG=1)")

    os.makedirs(os.path.dirname(app.config["DATABASE_URL"].replace("sqlite:///", "")), exist_ok=True)

    init_db(app)
    app.extensions["catalogue"] = Catalogue.load(app.config["EXERCISES_PATH"])

    from .services import settings as settings_service

    def _current_settings():
        try:
            return settings_service.get_settings(app.extensions["db"].session)
        except Exception:  # pragma: no cover - defensive (e.g. DB not ready)
            return dict(settings_service.DEFAULT_SETTINGS)

    from datetime import date as _date

    @app.context_processor
    def inject_settings():
        return {"settings": _current_settings(), "today_iso": _date.today().isoformat()}

    app.jinja_env.filters["display_weight"] = settings_service.display_weight

    def _display_volume(value, units="kg"):
        if value is None:
            return "0"
        converted = settings_service.from_kg(value, units)
        rounded = round(converted, 1)
        return str(int(rounded)) if float(rounded).is_integer() else str(rounded)

    app.jinja_env.filters["display_volume"] = _display_volume

    from .services import training as training_service

    app.jinja_env.globals["SET_TYPES"] = training_service.SET_TYPES
    app.jinja_env.globals["TRACKING_MODES"] = training_service.TRACKING_MODES

    @app.context_processor
    def inject_csrf():
        return {"csrf_token": csrf.get_token, "csrf_input": csrf.input_field}

    @app.context_processor
    def inject_current_user():
        import flask

        return {"current_user": flask.g.get("user")}

    @app.before_request
    def load_request_user():
        """Bind the request's database session to the logged-in account."""
        import flask

        from .services import accounts

        flask.g.user = None
        uid = flask.session.get("user_id")
        if uid is None:
            return None
        db = app.extensions["db"].session
        scope.bind_user(db, uid)
        user = accounts.find_user(db, uid)
        if user is None:
            flask.session.clear()
            return None
        flask.g.user = user
        return None

    @app.before_request
    def require_login():
        import flask

        public_endpoints = {
            "auth.login", "auth.login_submit", "auth.setup", "auth.setup_submit",
            "pwa.healthz", "pwa.service_worker", "pwa.manifest", "pages.offline",
            "media.serve", "static",
        }
        if flask.request.endpoint in public_endpoints:
            return None
        if flask.g.get("user") is not None:
            return None
        if flask.request.path.startswith("/api/"):
            return flask.jsonify({"error": "login required"}), 401
        next_path = flask.request.full_path if flask.request.query_string else flask.request.path
        return flask.redirect(flask.url_for("auth.login", next=next_path))

    @app.before_request
    def enforce_csrf():
        """Reject unsafe requests that do not carry the session's CSRF token."""
        from flask import jsonify, request

        if request.path == "/healthz" or csrf.is_safe_method(request.method):
            return None
        if csrf.validate():
            return None
        if request.path.startswith("/api/"):
            return jsonify({"error": "invalid csrf token"}), 403
        return "Invalid or missing CSRF token.", 400

    from .routes import register_blueprints

    register_blueprints(app)

    @app.errorhandler(404)
    def not_found(_error):  # pragma: no cover - simple render
        from flask import render_template

        return render_template("404.html"), 404

    @app.teardown_appcontext
    def remove_session(_error=None):
        app.extensions["db"].session.remove()

    return app
