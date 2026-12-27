"""HTTP-level isolation between two family accounts."""

import pytest

from app.services import accounts
from conftest import login_test_client


def _member_client(app, username="ana", password="anapassword1"):
    with app.app_context():
        session = app.extensions["db"].session
        user = accounts.create_user(session, username, password)
        session.commit()
        user_id = user.id
        session.remove()
    return user_id, login_test_client(app, user_id)


def _tester_data(client):
    plan = client.post("/plans", data={"name": "Tester plan"})
    plan_id = int(plan.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    workout = client.post("/plans/%d/start" % plan_id)
    workout_id = int(workout.headers["Location"].rstrip("/").split("/")[-1])
    program = client.post("/programs", data={"name": "Tester program"})
    program_id = int(program.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/measurements", data={"date": "2026-01-01", "weight": "80"})
    custom = client.post("/exercises/new", data={
        "name": "Tester Sled", "primary_muscles": "quads",
        "pattern": "accessory", "tracking": "weight_reps",
        "level": "beginner", "mechanics": "compound"})
    assert custom.status_code == 302
    return {"plan": plan_id, "workout": workout_id, "program": program_id}


def test_member_cannot_see_or_touch_another_members_data(app, client):
    ids = _tester_data(client)
    _, ana = _member_client(app)

    # lists are empty / filtered
    for path in ("/plans", "/workouts", "/programs", "/measurements", "/progress"):
        body = ana.get(path).get_data(as_text=True)
        assert "Tester plan" not in body
        assert "Tester program" not in body
    api_plans = ana.get("/api/plans").get_json()["plans"]
    assert api_plans == []
    assert ana.get("/api/workouts").get_json()["workouts"] == []
    assert ana.get("/api/measurements").get_json()["measurements"] == []
    assert ana.get("/api/custom-exercises").get_json()["custom_exercises"] == []
    assert ana.get("/api/programs").get_json()["programs"] == []

    # direct access by id is 404 on pages and API
    page_urls = [
        "/plans/%d" % ids["plan"],
        "/workouts/%d" % ids["workout"],
        "/programs/%d" % ids["program"],
    ]
    for path in page_urls:
        assert ana.get(path).status_code == 404, path

    assert ana.get("/api/plans/%d" % ids["plan"]).status_code == 404
    assert ana.patch("/api/plans/%d" % ids["plan"],
                     json={"name": "Stolen"}).status_code == 404
    assert ana.delete("/api/plans/%d" % ids["plan"]).status_code == 404
    assert ana.post("/api/plans/%d/duplicate" % ids["plan"]).status_code == 404
    assert ana.get("/api/workouts/%d" % ids["workout"]).status_code == 404
    assert ana.patch("/api/workouts/%d" % ids["workout"],
                     json={"name": "Stolen"}).status_code == 404
    assert ana.delete("/api/workouts/%d" % ids["workout"]).status_code == 404
    assert ana.post("/api/workouts/%d/finish" % ids["workout"]).status_code == 404
    assert ana.get("/api/programs/%d" % ids["program"]).status_code == 404
    assert ana.delete("/api/programs/%d" % ids["program"]).status_code == 404
    assert ana.get("/api/progress/overview").get_json()["workouts"] == 0
    assert ana.get("/api/exercises/push_up/history").get_json()["sessions"] == []
    # page POSTs on foreign ids are 404 too
    assert ana.post("/plans/%d/delete" % ids["plan"]).status_code == 404
    assert ana.post("/workouts/%d/delete" % ids["workout"]).status_code == 404
    assert ana.post("/programs/%d/delete" % ids["program"]).status_code == 404
    # tester's data still exists
    assert client.get("/plans/%d" % ids["plan"]).status_code == 200
    assert len(client.get("/api/plans").get_json()["plans"]) == 1


def test_member_cannot_start_a_workout_from_another_members_plan(app, client):
    ids = _tester_data(client)
    _, ana = _member_client(app)
    assert ana.post("/api/workouts", json={"plan_id": ids["plan"]}).status_code == 404
    assert ana.post("/plans/%d/start" % ids["plan"]).status_code == 404
    assert ana.post("/api/workouts", json={"plan_id": None}).status_code in (201, 409)


def test_favorites_and_custom_exercises_are_independent_over_http(app, client):
    client.post("/exercises/new", data={
        "name": "Shared Name", "primary_muscles": "quads",
        "pattern": "accessory", "tracking": "weight_reps",
        "level": "beginner", "mechanics": "compound"})
    client.post("/exercises/push_up/favorite")
    _, ana = _member_client(app)

    assert ana.get("/api/favorites").get_json()["favorites"] == []
    assert ana.get("/api/exercises/custom_shared_name").status_code == 404
    created = ana.post("/exercises/new", data={
        "name": "Shared Name", "primary_muscles": "chest",
        "pattern": "accessory", "tracking": "weight_reps",
        "level": "beginner", "mechanics": "compound"})
    assert created.status_code == 302
    assert ana.get("/api/exercises/custom_shared_name").status_code == 200
    ana.post("/api/exercises/push_up/favorite")
    assert ana.get("/api/favorites").get_json()["favorites"] == ["push_up"]
    assert client.get("/api/favorites").get_json()["favorites"] == ["push_up"]
    # deleting a favorite on one account keeps the other
    client.post("/exercises/push_up/favorite")
    assert client.get("/api/favorites").get_json()["favorites"] == []
    assert ana.get("/api/favorites").get_json()["favorites"] == ["push_up"]


def test_onboarding_and_starter_plans_are_per_user(app, client):
    client.post("/welcome", data={
        "skip": "1"}, headers={"X-CSRF-Token": _token(client)})
    client.post("/plans", data={"name": "Tester plan"})
    assert client.get("/").status_code == 200

    _, ana = _member_client(app)
    home = ana.get("/")
    assert home.status_code == 302
    assert home.headers["Location"].endswith("/welcome")
    done = ana.post("/welcome", data={
        "weekly_goal": "3", "default_rest_seconds": "90", "week_start": "monday",
        "theme": "system", "bar_weight": "20", "plates": "25, 20, 15, 10, 5, 2.5, 1.25"},
        headers={"X-CSRF-Token": _token(ana)})
    assert done.status_code == 302
    ana_plans = {p["name"] for p in ana.get("/api/plans").get_json()["plans"]}
    assert ana_plans == {"Arms", "Core", "Legs", "Full Body"}
    tester_plans = {p["name"] for p in client.get("/api/plans").get_json()["plans"]}
    assert tester_plans == {"Tester plan"}
    assert ana.get("/api/settings").get_json()["weekly_goal"] == 3
    assert client.get("/api/settings").get_json()["weekly_goal"] == 4
    assert client.get("/").status_code == 200


def test_each_member_can_have_an_active_workout_at_once(app, client):
    tester_workout = client.post("/workouts")
    tester_id = int(tester_workout.headers["Location"].rstrip("/").split("/")[-1])
    _, ana = _member_client(app)
    ana_workout = ana.post("/workouts")
    ana_id = int(ana_workout.headers["Location"].rstrip("/").split("/")[-1])
    assert ana_id != tester_id
    assert ana.get("/api/workouts/%d" % ana_id).status_code == 200
    assert ana.get("/api/workouts/%d" % tester_id).status_code == 404
    second = ana.post("/workouts")
    assert second.headers["Location"].endswith("/workouts/%d" % ana_id)
    assert client.post("/workouts").headers["Location"].endswith(
        "/workouts/%d" % tester_id)


def test_http_export_and_import_are_scoped(app, client):
    client.post("/plans", data={"name": "Tester plan"})
    _, ana = _member_client(app)
    exported = ana.get("/api/export").get_json()
    assert exported["plans"] == []
    assert exported["workouts"] == []
    ana.post("/api/import", json={
        "mode": "replace",
        "data": {"plans": [{"name": "Ana plan"}]}})
    assert [p["name"] for p in ana.get("/api/plans").get_json()["plans"]] == ["Ana plan"]
    assert [p["name"] for p in client.get("/api/plans").get_json()["plans"]] == [
        "Tester plan"]
    csv_text = ana.get("/api/export/workouts.csv").get_data(as_text=True)
    assert csv_text.strip().count("\n") == 0


def test_deleted_members_session_no_longer_works(app, client):
    member_id, ana = _member_client(app)
    assert ana.get("/").status_code in (200, 302)
    admin_delete = client.post("/users/%d/delete" % member_id, data={"confirm": "1"})
    assert admin_delete.status_code == 302
    response = ana.get("/plans")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]
    assert ana.get("/api/plans").status_code == 401


def _token(client):
    with client.session_transaction() as sess:
        return sess["csrf_token"]
