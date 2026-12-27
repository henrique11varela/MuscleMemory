"""Phase 2 gap closure: insights, PRs, history, discovery, measurements, metric-only, PWA."""

import re
from datetime import date, datetime, timedelta

import pytest

from app.models import Setting
from app.services import progress, training


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _workout(session, catalogue, day, exercise_id, sets, duration_minutes=45):
    workout = training.start_workout(session, catalogue)
    session.flush()
    workout.name = "Session"
    workout.started_at = datetime(day.year, day.month, day.day, 10, 0, 0)
    workout.finished_at = workout.started_at + timedelta(minutes=duration_minutes)
    exercise = training.add_workout_exercise(session, workout.id, exercise_id, catalogue)
    for index, payload in enumerate(sets):
        training.update_workout_set(session, exercise.sets[index].id, **payload)
    session.commit()
    return workout


def _plan(client, name):
    res = client.post("/plans", data={"name": name})
    return int(res.headers["Location"].rstrip("/").split("/")[-1])


def _add(client, plan_id, exercise_id):
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": exercise_id})


def _start_finish(client, plan_id, exercise_id, weight, reps, name, started, finished,
                  notes=""):
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": exercise_id})
    started_res = client.post("/plans/%d/start" % plan_id)
    workout_id = int(started_res.headers["Location"].rstrip("/").split("/")[-1])
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    payload = {"weight": str(weight), "reps": str(reps), "completed": "1"}
    client.post("/workout-sets/%d" % set_id, data=payload)
    client.post("/workouts/%d/finish" % workout_id)
    client.post("/workouts/%d" % workout_id, data={
        "name": name, "notes": notes,
        "started_at": started, "finished_at": finished})
    return workout_id


def test_overview_insights(session, catalogue):
    _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 60, "reps": 8, "completed": True},
        {"weight": 50, "reps": 10, "completed": True},
    ], duration_minutes=45)
    _workout(session, catalogue, date(2026, 12, 9), "push_up", [
        {"weight": 40, "reps": 10, "completed": True},
    ], duration_minutes=30)
    _workout(session, catalogue, date(2026, 11, 25), "bodyweight_squat", [
        {"weight": 80, "reps": 5, "completed": True},
    ], duration_minutes=60)
    data = progress.overview(session, today=date(2026, 12, 9), days=30,
                             catalogue=catalogue)
    assert data["period_days"] == 30
    assert data["workouts"] == 3
    assert len(data["most_trained"]) == 2
    top = data["most_trained"][0]
    assert top["exercise_id"] == "push_up"
    assert top["name"] == "Push-Up"
    assert top["sets"] == 3
    assert top["volume"] == 60 * 8 + 50 * 10 + 40 * 10
    assert data["most_trained"][1]["exercise_id"] == "bodyweight_squat"
    assert data["average_duration_seconds"] == (45 * 60 + 30 * 60 + 60 * 60) // 3
    assert data["frequency_per_week"] == 0.7  # 3 workouts in 30 days
    no_work = progress.overview(session, today=date(2026, 12, 20), days=1,
                                catalogue=catalogue)
    assert no_work["most_trained"] == []
    assert no_work["average_duration_seconds"] is None
    assert no_work["frequency_per_week"] == 0.0


def test_best_set_volume_pr(session, catalogue):
    first = _workout(session, catalogue, date(2026, 12, 1), "push_up", [
        {"weight": 60, "reps": 8, "completed": True},
        {"weight": 50, "reps": 10, "completed": True},
        {"weight": 100, "reps": 10, "completed": True, "set_type": "warmup"},
    ])
    records = progress.personal_records(session, catalogue)
    assert records[0]["best_set_volume"] == 500
    history = training.exercise_history(session, "push_up")
    assert history["prs"]["best_set_volume"] == 500

    second = _workout(session, catalogue, date(2026, 12, 8), "push_up", [
        {"weight": 70, "reps": 8, "completed": True},
    ])
    prs = {pr["type"]: pr for pr in progress.workout_prs(session, second.id)}
    assert prs["best_set_volume"]["value"] == 560
    assert prs["best_set_volume"]["previous"] == 500
    history = training.exercise_history(session, "push_up")
    assert history["prs"]["best_set_volume"] == 560


def test_progress_api_insights_and_page(client):
    workout = client.post("/api/workouts", json={}).get_json()
    workout = client.post("/api/workouts/%d/exercises" % workout["id"],
                          json={"exercise_id": "push_up"}).get_json()
    set_id = workout["exercises"][0]["sets"][0]["id"]
    client.patch("/api/workout-sets/%d" % set_id,
                 json={"weight": 60, "reps": 8, "completed": True})
    finished = client.post("/api/workouts/%d/finish" % workout["id"]).get_json()
    prs = client.get("/api/workouts/%d/prs" % workout["id"]).get_json()["prs"]
    assert any(pr["type"] == "best_set_volume" for pr in finished["new_prs"])
    assert any(pr["type"] == "best_set_volume" for pr in prs)

    overview = client.get("/api/progress/overview?days=30").get_json()
    assert overview["period_days"] == 30
    assert overview["most_trained"][0]["exercise_id"] == "push_up"
    assert overview["most_trained"][0]["name"] == "Push-Up"
    assert overview["most_trained"][0]["volume"] == 480
    assert overview["average_duration_seconds"] is not None
    assert overview["frequency_per_week"] >= 0
    assert client.get("/api/progress/overview?days=bad").status_code == 422
    assert client.get("/api/progress/overview?days=0").status_code == 422

    page = client.get("/progress?days=30").get_data(as_text=True)
    assert "Most trained" in page and "Push-Up" in page
    assert "Average duration" in page
    assert "Frequency" in page
    assert 'name="days"' in page


def test_history_filters_and_metric_volume(client):
    push_plan = _plan(client, "Push Plan")
    push_workout = _start_finish(client, push_plan, "push_up", 50, 10,
                                 "Heavy Push", "2026-12-01T10:00",
                                 "2026-12-01T11:00", notes="deload week")
    legs_plan = _plan(client, "Legs Plan")
    legs_workout = _start_finish(client, legs_plan, "bodyweight_squat", 80, 5,
                                 "Leg Day", "2026-12-10T10:00",
                                 "2026-12-10T11:00")

    body = client.get("/workouts").get_data(as_text=True)
    assert 'name="q"' in body and 'name="plan_id"' in body
    assert 'name="from"' in body and 'name="to"' in body
    assert "Heavy Push" in body and "Leg Day" in body
    assert "volume 500 kg" in body

    by_query = client.get("/workouts?q=deload").get_data(as_text=True)
    assert "Heavy Push" in by_query and "Leg Day" not in by_query
    by_exercise = client.get("/workouts?q=Push-Up").get_data(as_text=True)
    assert "Heavy Push" in by_exercise and "Leg Day" not in by_exercise
    by_plan = client.get("/workouts?plan_id=%d" % legs_plan).get_data(as_text=True)
    assert "Leg Day" in by_plan and "Heavy Push" not in by_plan
    by_date = client.get("/workouts?from=2026-12-05&to=2026-12-12").get_data(as_text=True)
    assert "Leg Day" in by_date and "Heavy Push" not in by_date
    assert client.get("/workouts?from=nope").status_code == 400
    empty = client.get("/workouts?q=nothingmatches").get_data(as_text=True)
    assert "No finished workouts" in empty or "No workouts match" in empty

    api_query = client.get("/api/workouts?q=deload").get_json()
    assert api_query["count"] == 1
    assert api_query["workouts"][0]["id"] == push_workout
    api_plan = client.get("/api/workouts?plan_id=%d" % legs_plan).get_json()
    assert [w["id"] for w in api_plan["workouts"]] == [legs_workout]
    api_date = client.get("/api/workouts?from=2026-12-05&to=2026-12-12").get_json()
    assert [w["id"] for w in api_date["workouts"]] == [legs_workout]
    assert client.get("/api/workouts?from=nope").status_code == 422


def test_used_in_plans_on_exercise_page(client):
    push_id = _plan(client, "Push Plan")
    _add(client, push_id, "push_up")
    other_id = _plan(client, "Leg Plan")
    _add(client, other_id, "bodyweight_squat")
    body = client.get("/exercises/push_up").get_data(as_text=True)
    assert "Used in plans" in body
    used = body.split("Used in plans", 1)[1].split("</section>", 1)[0]
    assert "/plans/%d" % push_id in used
    assert "Push Plan" in used
    assert "/plans/%d" % other_id not in used


def test_recents_and_favorites_in_pickers(client):
    # older workout: squat
    first = client.post("/workouts").get_json() if False else None
    started = client.post("/workouts")
    wid1 = int(started.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d/exercises" % wid1, data={"exercise_id": "bodyweight_squat"})
    client.post("/workouts/%d/finish" % wid1)
    # newer workout: push_up (active is enough; finish for consistency)
    started = client.post("/workouts")
    wid2 = int(started.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d/exercises" % wid2, data={"exercise_id": "push_up"})
    client.post("/workouts/%d/finish" % wid2)
    client.post("/exercises/db_row/favorite", data={"next": "/exercises/db_row"})

    recent = client.get("/api/exercises?recent=1").get_json()
    assert [item["id"] for item in recent["results"][:2]] == ["push_up", "bodyweight_squat"]

    plan_id = _plan(client, "Picker")
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Recent" in body and "Favorites" in body
    assert "Push-Up" in body and "Dumbbell Row" in body
    assert "Bodyweight Squat" in body

    # workout add-exercise picker also shows suggestions
    started = client.post("/workouts")
    wid3 = int(started.headers["Location"].rstrip("/").split("/")[-1])
    wbody = client.get("/workouts/%d" % wid3).get_data(as_text=True)
    assert "Recent" in wbody and "Push-Up" in wbody
    # during search a Recent section is still present
    search = client.get("/plans/%d?q=pistol" % plan_id).get_data(as_text=True)
    assert "Pistol Squat" in search and "Recent" in search


def test_measurements_edit_all_fields_and_chart_metric(client):
    payload = {
        "date": "2026-12-01", "weight": "80.5", "body_fat_pct": "18",
        "neck": "38", "shoulders": "120", "chest": "100", "waist": "82",
        "hips": "95", "biceps_l": "35", "biceps_r": "35.5",
        "forearms_l": "28", "forearms_r": "28", "thighs_l": "58", "thighs_r": "58",
        "calves_l": "37", "calves_r": "37", "note": "morning"}
    added = client.post("/measurements", data=payload)
    assert added.status_code == 302
    body = client.get("/measurements?metric=waist").get_data(as_text=True)
    assert 'name="metric"' in body
    assert "Waist (cm)" in body
    assert '"values": [82' in body or '"values":[82' in body
    assert 'option value="waist" selected' in body
    assert 'name="neck"' in body and 'name="shoulders"' in body
    assert 'name="calves_r"' in body
    row_id = int(re.search(r'action="/measurements/(\d+)/delete"', body).group(1))
    assert 'action="/measurements/%d"' % row_id in body
    assert 'value="38.0"' in body or 'value="38"' in body

    fat = client.get("/measurements?metric=body_fat_pct").get_data(as_text=True)
    assert "Body fat" in fat and '"values": [18' in fat
    invalid = client.get("/measurements?metric=bogus").get_data(as_text=True)
    assert "Body weight (kg)" in invalid

    edited = client.post("/measurements/%d" % row_id, data={
        "date": "2026-12-02", "weight": "79.8", "body_fat_pct": "17.5",
        "neck": "39", "shoulders": "121", "chest": "101", "waist": "81.5",
        "hips": "94", "biceps_l": "35", "biceps_r": "35.5",
        "forearms_l": "28", "forearms_r": "28", "thighs_l": "58",
        "thighs_r": "58", "calves_l": "37", "calves_r": "37", "note": "cut"})
    assert edited.status_code == 302
    after = client.get("/measurements?metric=neck").get_data(as_text=True)
    assert "Neck (cm)" in after
    assert '"values": [39' in after
    assert "79.8" in after and "cut" in after
    assert "2026-12-02" in after


def test_metric_only_settings_service_and_api(client, session):
    assert client.get("/settings").status_code == 200
    body = client.get("/settings").get_data(as_text=True)
    assert 'name="units"' not in body
    assert 'value="lb"' not in body
    assert "kg" in body and "cm" in body
    bad = client.post("/settings", data={"section": "settings", "units": "lb"})
    assert bad.status_code == 400
    assert "units must be kg" in bad.get_data(as_text=True)
    saved = client.post("/settings", data={"section": "settings", "theme": "dark",
                                           "default_rest_seconds": "120",
                                           "weekly_goal": "5", "week_start": "sunday",
                                           "sound": "1"})
    assert saved.status_code == 302
    assert client.get("/api/settings").get_json()["units"] == "kg"
    assert client.patch("/api/settings", json={"units": "lb"}).status_code == 422
    assert client.patch("/api/settings", json={"weekly_goal": 5}).get_json()["units"] == "kg"
    # an old stored lb value falls back to kg
    session.add(Setting(key="units", value='"lb"'))
    session.commit()
    from app.services import settings as settings_service
    assert settings_service.get_settings(session)["units"] == "kg"


def test_manifest_shortcuts_and_sw(client):
    manifest = client.get("/manifest.webmanifest").get_json()
    shortcuts = {item["name"]: item["url"] for item in manifest["shortcuts"]}
    assert shortcuts.get("Workout") == "/workouts"
    assert shortcuts.get("Plans") == "/plans"
    assert shortcuts.get("Progress") == "/progress"
    sw = client.get("/sw.js").get_data(as_text=True)
    assert "/offline" in sw
    assert "muscle-memory-v3" in sw
