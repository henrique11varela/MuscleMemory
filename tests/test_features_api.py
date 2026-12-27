"""API tests for settings, measurements, custom exercises, progress, export, programs."""

import json


def test_settings_api(client):
    assert client.get("/api/settings").get_json()["units"] == "kg"
    updated = client.patch("/api/settings", json={"weekly_goal": 5,
                                                  "auto_start_rest": True})
    assert updated.status_code == 200
    body = updated.get_json()
    assert body["units"] == "kg" and body["weekly_goal"] == 5
    assert body["auto_start_rest"] is True
    assert client.patch("/api/settings", json={"units": "lb"}).status_code == 422
    bad = client.patch("/api/settings", json={"units": "stone"})
    assert bad.status_code == 422
    assert client.patch("/api/settings", json={"nope": 1}).status_code == 422


def test_measurements_api(client):
    created = client.post("/api/measurements", json={
        "date": "2026-12-01", "weight_kg": 80.5, "waist": 82, "note": "morning"})
    assert created.status_code == 201
    row = created.get_json()
    assert row["weight_kg"] == 80.5
    listing = client.get("/api/measurements").get_json()
    assert len(listing["measurements"]) == 1
    patched = client.patch("/api/measurements/%d" % row["id"], json={"waist": 81})
    assert patched.status_code == 200 and patched.get_json()["waist"] == 81
    assert client.post("/api/measurements", json={"date": "bad"}).status_code == 422
    assert client.delete("/api/measurements/%d" % row["id"]).status_code == 204
    assert client.patch("/api/measurements/999", json={"waist": 80}).status_code == 404


def test_custom_exercise_and_favorites_api(client):
    created = client.post("/api/custom-exercises", json={
        "name": "Landmine Press", "pattern": "vertical_push",
        "primaryMuscles": ["chest"], "equipment": ["barbell"],
        "tracking": "weight_reps", "instructions": ["Press it."]})
    assert created.status_code == 201
    custom = created.get_json()
    assert custom["exercise_id"] == "custom_landmine_press"
    listed = client.get("/api/exercises?q=landmine").get_json()
    assert listed["results"][0]["id"] == "custom_landmine_press"
    detail = client.get("/api/exercises/custom_landmine_press")
    assert detail.status_code == 200 and detail.get_json()["custom"] is True
    patched = client.patch("/api/custom-exercises/%d" % custom["id"],
                           json={"notes": "Gym only"})
    assert patched.status_code == 200 and patched.get_json()["notes"] == "Gym only"
    assert client.post("/api/custom-exercises", json={"name": "Bad", "pattern": "yoga",
                                                      "primaryMuscles": ["chest"]}).status_code == 422

    fav = client.post("/api/exercises/push_up/favorite", json={})
    assert fav.get_json()["favorite"] is True
    assert client.get("/api/favorites").get_json()["favorites"] == ["push_up"]
    filtered = client.get("/api/exercises?favorites=1").get_json()
    assert [e["id"] for e in filtered["results"]] == ["push_up"]
    assert client.post("/api/exercises/push_up/favorite", json={"favorite": False}).get_json()["favorite"] is False
    assert client.post("/api/exercises/nope/favorite", json={}).status_code == 404
    archived = client.delete("/api/custom-exercises/%d" % custom["id"])
    assert archived.status_code == 200 and archived.get_json()["archived"] is True


def test_progress_api(client):
    # seed one workout with push_up set
    workout = client.post("/api/workouts", json={}).get_json()
    workout = client.post("/api/workouts/%d/exercises" % workout["id"],
                          json={"exercise_id": "push_up"}).get_json()
    set_id = workout["exercises"][0]["sets"][0]["id"]
    client.patch("/api/workout-sets/%d" % set_id,
                 json={"weight": 60, "reps": 8, "completed": True})
    finished = client.post("/api/workouts/%d/finish" % workout["id"])
    assert finished.status_code == 200
    assert isinstance(finished.get_json()["new_prs"], list)

    overview = client.get("/api/progress/overview").get_json()
    assert overview["workouts"] == 1
    assert overview["volume"] == 480
    assert overview["sets"] == 1
    calendar = client.get("/api/progress/calendar").get_json()
    assert len(calendar["days"]) >= 28
    muscles = client.get("/api/progress/muscles?days=30").get_json()["muscles"]
    assert any(item["muscle"] == "chest" for item in muscles)
    records = client.get("/api/progress/records").get_json()["records"]
    assert records[0]["exercise_id"] == "push_up"
    chart = client.get("/api/progress/exercises/push_up/chart?metric=1rm&range=all").get_json()
    assert chart["points"][-1]["value"] == round(60 * (1 + 8 / 30), 1)
    assert client.get("/api/progress/exercises/push_up/chart?metric=bad").status_code == 422
    assert client.get("/api/progress/exercises/nope/chart").status_code == 404
    prs = client.get("/api/workouts/%d/prs" % workout["id"]).get_json()["prs"]
    assert prs


def test_calculators_api(client):
    plate = client.get("/api/calculators/plate?weight=100&bar=20").get_json()
    assert plate["plates"] == [25, 15]
    assert plate["loaded_kg"] == 100
    assert client.get("/api/calculators/plate?weight=abc").status_code == 422
    one_rm = client.get("/api/calculators/1rm?weight=100&reps=5").get_json()
    assert one_rm["epley"] == 116.7
    assert one_rm["brzycki"] == 112.5
    assert len(one_rm["percent_table"]) > 0
    assert client.get("/api/calculators/1rm?weight=0&reps=5").status_code == 422


def test_export_import_api(client):
    workout = client.post("/api/workouts", json={}).get_json()
    backup = client.get("/api/export").get_json()
    assert backup["version"] == 1
    assert len(backup["workouts"]) == 1
    csv_response = client.get("/api/export/workouts.csv")
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.mimetype
    assert b"workout_id" in csv_response.data

    imported = client.post("/api/import", json={"mode": "merge", "data": backup})
    assert imported.status_code == 200
    assert imported.get_json()["workouts"] == 1
    assert client.post("/api/import", json={"mode": "merge", "data": "nope"}).status_code == 422


def test_programs_and_generator_api(client):
    plan = client.post("/api/plans", json={"name": "Push"}).get_json()
    created = client.post("/api/programs", json={
        "name": "Block", "weeks": 2, "days_per_week": 2, "goal": "strength",
        "start_date": "2026-12-07"})
    assert created.status_code == 201
    program = created.get_json()
    assert len(program["days"]) == 4
    day = program["days"][0]
    updated = client.post("/api/programs/%d/days" % program["id"], json={
        "week_index": 0, "day_index": 0, "plan_id": plan["id"], "title": "Push A"})
    assert updated.status_code == 200
    assert updated.get_json()["days"][0]["plan_id"] == plan["id"]
    progress = client.get("/api/programs/%d/progress" % program["id"]).get_json()
    assert progress["total"] == 4 and progress["completed"] == 0
    today = client.get("/api/programs/today").get_json()["schedule"]
    assert isinstance(today, list)
    listing = client.get("/api/programs").get_json()["programs"]
    assert listing[0]["name"] == "Block"
    assert client.post("/api/programs", json={"name": "", "weeks": 1}).status_code == 422

    generated = client.post("/api/programs/generate", json={
        "days_per_week": 3, "goal": "hypertrophy"}).get_json()["generated"]
    assert generated["days_per_week"] == 3
    saved = client.post("/api/programs/generate", json={
        "days_per_week": 3, "goal": "hypertrophy", "save": True,
        "start_date": "2026-12-07"})
    assert saved.status_code == 201
    assert saved.get_json()["program"]["name"] == "3-Day Hypertrophy Program"
    assert client.delete("/api/programs/%d" % program["id"]).status_code == 204


def test_phase1_api_extras(client):
    plan = client.post("/api/plans", json={"name": "Push"}).get_json()
    added = client.post("/api/plans/%d/exercises" % plan["id"],
                        json={"exercise_id": "plank"}).get_json()
    exercise = added["exercises"][0]
    assert exercise["tracking"] == "duration"
    superset = client.patch("/api/plan-exercises/%d" % exercise["id"],
                            json={"superset_group": 1})
    assert superset.status_code == 200
    assert superset.get_json()["exercises"][0]["superset_label"] == "A1"

    started = client.post("/api/workouts", json={"client_id": "w-1"})
    assert started.status_code == 201
    workout = started.get_json()
    repeated = client.post("/api/workouts", json={"client_id": "w-1"})
    assert repeated.status_code == 201 and repeated.get_json()["id"] == workout["id"]

    plank = client.post("/api/workouts/%d/exercises" % workout["id"],
                        json={"exercise_id": "plank"}).get_json()["exercises"][0]
    set_id = plank["sets"][0]["id"]
    assert client.patch("/api/workout-sets/%d" % set_id,
                        json={"completed": True}).status_code == 422
    done = client.patch("/api/workout-sets/%d" % set_id,
                        json={"duration_seconds": 45, "completed": True,
                              "set_type": "amrap"})
    assert done.status_code == 200
    payload = done.get_json()
    assert payload["exercises"][0]["sets"][0]["duration_seconds"] == 45
    assert payload["exercises"][0]["sets"][0]["set_type"] == "amrap"
    client.post("/api/workouts/%d/finish" % workout["id"])
    assert client.post("/api/workouts/%d/repeat" % workout["id"]).status_code == 201
    assert client.post("/api/workouts/%d/save-as-plan" % workout["id"],
                       json={"name": "Saved"}).status_code == 201
