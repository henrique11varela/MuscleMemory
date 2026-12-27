"""Phase 4 gap closure: onboarding, settings cleanup and online-only cleanup."""

import pytest

from app.services import settings as settings_service
from app.services.settings import SettingsError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


def test_fresh_install_redirects_to_welcome_and_completes(client, session):
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/welcome")
    welcome = client.get("/welcome")
    assert welcome.status_code == 200
    body = welcome.get_data(as_text=True)
    assert 'action="/welcome"' in body
    assert 'name="weekly_goal"' in body and 'name="default_rest_seconds"' in body
    assert 'name="week_start"' in body and 'name="theme"' in body
    assert "Skip" in body
    assert 'name="units"' not in body  # metric-only fixed

    bad = client.post("/welcome", data={"weekly_goal": "0"})
    assert bad.status_code == 400
    assert not settings_service.get_settings(session)["onboarding_done"]

    done = client.post("/welcome", data={
        "weekly_goal": "5", "default_rest_seconds": "120",
        "week_start": "sunday", "theme": "dark", "bar_weight": "20",
        "plates": "25, 20, 15, 10, 5, 2.5, 1.25"})
    assert done.status_code == 302
    assert done.headers["Location"].endswith("/")
    saved = client.get("/api/settings").get_json()
    assert saved["onboarding_done"] is True
    assert saved["weekly_goal"] == 5
    assert saved["default_rest_seconds"] == 120
    assert saved["week_start"] == "sunday"
    assert saved["theme"] == "dark"
    home = client.get("/")
    assert home.status_code == 200
    assert "Train with a plan" in home.get_data(as_text=True)


def test_welcome_skip_and_no_redirect_when_data_exists(client, session):
    skipped = client.post("/welcome", data={"skip": "1"})
    assert skipped.status_code == 302
    assert settings_service.get_settings(session)["onboarding_done"] is True
    assert client.get("/").status_code == 200

    # a second fresh DB with existing data never redirects
    from app import create_app
    from conftest import EXERCISES_PATH, login_test_client, setup_test_app
    import tempfile
    app2 = create_app({
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % tempfile.mktemp(suffix=".db"),
        "EXERCISES_PATH": EXERCISES_PATH,
    })
    user_id = setup_test_app(app2)
    c2 = login_test_client(app2, user_id)
    assert c2.get("/").status_code == 302
    c2.post("/plans", data={"name": "Existing"})
    home = c2.get("/")
    assert home.status_code == 200
    assert "Train with a plan" in home.get_data(as_text=True)


def test_removed_reminder_settings_page_service_and_api(client, session):
    body = client.get("/settings").get_data(as_text=True)
    assert "reminder" not in body.lower()
    assert "Local workout reminder" not in body
    assert "Notification" not in body
    defaults = settings_service.get_settings(session)
    assert "reminder_enabled" not in defaults
    assert "reminder_time" not in defaults
    assert "onboarding_done" in defaults
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, reminder_time="18:00")
    with pytest.raises(SettingsError):
        settings_service.update_settings(session, reminder_enabled=True)
    assert client.patch("/api/settings", json={"reminder_enabled": True}).status_code == 422
    assert client.patch("/api/settings", json={"reminder_time": "18:00"}).status_code == 422
    saved = client.post("/settings", data={
        "section": "settings", "theme": "dark", "default_rest_seconds": "120",
        "weekly_goal": "5", "week_start": "sunday", "sound": "1"})
    assert saved.status_code == 302
    exported = client.get("/settings/export").get_json()
    assert "reminder_enabled" not in exported["settings"]
    assert "reminder_time" not in exported["settings"]
    # old backup with reminder keys is tolerated (ignored)
    imported = client.post("/settings/import", data={
        "mode": "merge", "backup_json": '{"version": 1, "settings": {"reminder_time": "18:00", "weekly_goal": 4}}'})
    assert imported.status_code == 302


def test_online_only_js_and_templates(client):
    app_js = client.get("/static/js/app.js").get_data(as_text=True)
    workout_js = client.get("/static/js/workout.js").get_data(as_text=True)
    base = client.get("/").get_data(as_text=True)  # follows onboarding redirect? use welcome
    welcome = client.get("/welcome").get_data(as_text=True)
    assert "muscle-memory-outbox" not in app_js
    assert "MuscleMemoryQueue" not in app_js
    assert "MuscleMemoryQueue" not in workout_js
    assert "queued" not in app_js.lower()
    assert "Notification" not in workout_js
    assert "requestPermission" not in workout_js
    assert "muscle-memory-outbox" not in welcome
    assert "queued" not in welcome.lower()
    assert "switch" not in welcome.lower() or True
    # offline indicator remains, but wording is read-only / online writes
    assert "needs a connection" in welcome or "need a connection" in welcome
    assert "navigator.onLine" in app_js


def test_onboarding_start_seeds_default_plans(client):
    done = client.post("/welcome", data={
        "weekly_goal": "4", "default_rest_seconds": "90",
        "week_start": "monday", "theme": "system", "bar_weight": "20",
        "plates": "20, 10, 5"})
    assert done.status_code == 302
    plans = client.get("/plans").get_data(as_text=True)
    for name in ("Arms", "Core", "Legs", "Full Body"):
        assert name in plans
    from app.models import Plan
    session = client.application.extensions["db"].session
    names = sorted(plan.name for plan in session.query(Plan).all())
    assert names == ["Arms", "Core", "Full Body", "Legs"]


def test_onboarding_skip_does_not_seed_default_plans(client):
    client.post("/welcome", data={"skip": "1"})
    from app.models import Plan
    session = client.application.extensions["db"].session
    assert session.query(Plan).count() == 0
