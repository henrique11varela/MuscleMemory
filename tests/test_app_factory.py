"""App factory and configuration tests."""

import os

from app import create_app


def test_factory_returns_a_flask_app(app):
    from flask import Flask

    assert isinstance(app, Flask)


def test_config_overrides_are_applied(app):
    assert app.config["TESTING"] is True
    assert app.config["DATABASE_URL"].startswith("sqlite:///")


def test_database_engine_is_created(app):
    engine = app.extensions["db"].engine
    with engine.connect() as connection:
        assert connection.exec_driver_sql("select 1").scalar() == 1


def test_database_file_is_created(app):
    path = app.config["DATABASE_URL"].replace("sqlite:///", "")
    assert os.path.exists(path)


def test_healthz_reports_the_catalogue_size(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["status"] == "ok"
    assert payload["exercises"] >= 200
    assert payload["database"] == "ok"


def test_catalogue_is_loaded_once_per_app(app):
    catalogue = app.extensions["catalogue"]
    assert catalogue.count >= 200
    assert catalogue.get("push_up")["name"] == "Push-Up"
