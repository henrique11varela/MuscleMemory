"""JSON API for plans, workouts, sets and exercise history."""


def create_plan(client, name="Push Day", notes=""):
    response = client.post("/api/plans", json={"name": name, "notes": notes})
    assert response.status_code == 201, response.get_data(as_text=True)
    return response.get_json()


def test_plan_crud_api(client):
    plan = create_plan(client, "Push Day", "Chest focus")
    assert plan["id"] and plan["name"] == "Push Day"
    assert plan["exercises"] == []

    listing = client.get("/api/plans").get_json()
    assert [p["name"] for p in listing["plans"]] == ["Push Day"]

    fetched = client.get("/api/plans/%d" % plan["id"])
    assert fetched.status_code == 200
    assert fetched.get_json()["notes"] == "Chest focus"

    patched = client.patch("/api/plans/%d" % plan["id"], json={"name": "Push A"})
    assert patched.status_code == 200
    assert patched.get_json()["name"] == "Push A"
    assert patched.get_json()["notes"] == "Chest focus"
    notes_only = client.patch("/api/plans/%d" % plan["id"], json={"notes": "Updated"})
    assert notes_only.get_json()["name"] == "Push A"
    assert notes_only.get_json()["notes"] == "Updated"

    deleted = client.delete("/api/plans/%d" % plan["id"])
    assert deleted.status_code == 204
    assert client.get("/api/plans/%d" % plan["id"]).status_code == 404


def test_plan_validation_errors(client):
    response = client.post("/api/plans", json={"name": "   "})
    assert response.status_code == 422
    assert "error" in response.get_json()
    assert client.post("/api/plans", json={}).status_code == 422
    assert client.get("/api/plans/999").status_code == 404
    assert client.patch("/api/plans/999", json={"name": "x"}).status_code == 404


def test_duplicate_plan_api(client):
    plan = create_plan(client, "Legs")
    client.post("/api/plans/%d/exercises" % plan["id"],
                json={"exercise_id": "bodyweight_squat"})
    response = client.post("/api/plans/%d/duplicate" % plan["id"])
    assert response.status_code == 201
    copy = response.get_json()
    assert copy["name"] == "Legs copy"
    assert copy["id"] != plan["id"]
    assert len(copy["exercises"]) == 1


def test_plan_exercise_api_and_catalogue_defaults(client):
    plan = create_plan(client)
    response = client.post(
        "/api/plans/%d/exercises" % plan["id"],
        json={"exercise_id": "band_clamshell", "rest_seconds": 75})
    assert response.status_code == 201
    body = response.get_json()
    exercise = body["exercises"][0]
    assert exercise["exercise_id"] == "band_clamshell"
    assert exercise["name"] == "Band Clamshell"
    assert exercise["rest_seconds"] == 75
    assert len(exercise["sets"]) == 3
    assert all(s["per_side"] for s in exercise["sets"])
    assert exercise["sets"][0]["reps_min"] == 15

    exercise_id = exercise["id"]
    patched = client.patch(
        "/api/plan-exercises/%d" % exercise_id,
        json={"rest_seconds": 90, "notes": "controlled"})
    assert patched.status_code == 200
    assert patched.get_json()["exercises"][0]["notes"] == "controlled"

    second = client.post(
        "/api/plans/%d/exercises" % plan["id"], json={"exercise_id": "push_up"}
    ).get_json()["exercises"][1]
    reordered = client.post(
        "/api/plans/%d/exercises/reorder" % plan["id"],
        json={"order": [second["id"], exercise_id]})
    assert reordered.status_code == 200
    assert [e["id"] for e in reordered.get_json()["exercises"]] == [second["id"], exercise_id]

    removed = client.delete("/api/plan-exercises/%d" % exercise_id)
    assert removed.status_code == 200
    assert len(removed.get_json()["exercises"]) == 1


def test_plan_exercise_validation(client):
    plan = create_plan(client)
    bad = client.post("/api/plans/%d/exercises" % plan["id"], json={"exercise_id": "nope"})
    assert bad.status_code == 422
    bad_rest = client.post(
        "/api/plans/%d/exercises" % plan["id"],
        json={"exercise_id": "push_up", "rest_seconds": -1})
    assert bad_rest.status_code == 422
    assert client.patch("/api/plan-exercises/999", json={"notes": "x"}).status_code == 404


def test_plan_set_api(client):
    plan = create_plan(client)
    plan = client.post(
        "/api/plans/%d/exercises" % plan["id"], json={"exercise_id": "push_up"}
    ).get_json()
    exercise = plan["exercises"][0]
    added = client.post(
        "/api/plan-exercises/%d/sets" % exercise["id"],
        json={"reps_min": 5, "reps_max": 5, "weight": 40, "per_side": False})
    assert added.status_code == 200
    sets = added.get_json()["exercises"][0]["sets"]
    assert len(sets) == 4
    new_set = sets[-1]
    assert new_set["weight"] == 40 and new_set["reps_min"] == 5

    patched = client.patch("/api/plan-sets/%d" % new_set["id"],
                           json={"weight": 45, "reps_max": 6})
    assert patched.status_code == 200
    assert patched.get_json()["exercises"][0]["sets"][-1]["weight"] == 45
    assert client.patch("/api/plan-sets/%d" % new_set["id"],
                        json={"weight": -3}).status_code == 422

    deleted = client.delete("/api/plan-sets/%d" % new_set["id"])
    assert deleted.status_code == 200
    assert len(deleted.get_json()["exercises"][0]["sets"]) == 3


def test_workout_lifecycle_api(client):
    plan = create_plan(client, "Push")
    plan = client.post(
        "/api/plans/%d/exercises" % plan["id"], json={"exercise_id": "push_up"}
    ).get_json()
    plan_exercise = plan["exercises"][0]

    started = client.post("/api/workouts", json={"plan_id": plan["id"]})
    assert started.status_code == 201
    workout = started.get_json()
    assert workout["plan_id"] == plan["id"]
    assert workout["name"] == "Push"
    assert workout["active"] is True
    exercise = workout["exercises"][0]
    assert exercise["exercise_id"] == "push_up"
    assert len(exercise["sets"]) == 3
    assert exercise["rest_seconds"] == 90
    assert exercise["sets"][0]["completed"] is False
    assert exercise["sets"][0]["target_reps_min"] == plan_exercise["sets"][0]["reps_min"]

    # second active workout is a conflict
    conflict = client.post("/api/workouts", json={})
    assert conflict.status_code == 409
    assert conflict.get_json()["active_id"] == workout["id"]

    listing = client.get("/api/workouts").get_json()
    assert listing["active"]["id"] == workout["id"]
    assert listing["count"] == 1

    set_id = exercise["sets"][0]["id"]
    logged = client.patch("/api/workout-sets/%d" % set_id,
                          json={"weight": 60, "reps": 8, "completed": True})
    assert logged.status_code == 200
    payload = logged.get_json()
    assert payload["exercises"][0]["sets"][0]["completed"] is True
    assert payload["exercises"][0]["sets"][0]["weight"] == 60
    assert payload["stats"]["sets"] == 1
    assert payload["stats"]["volume"] == 480

    # validation errors
    assert client.patch("/api/workout-sets/%d" % set_id, json={"weight": -2}).status_code == 422
    assert client.patch("/api/workout-sets/%d" % set_id, json={"reps": 0}).status_code == 422
    assert client.patch("/api/workout-sets/999", json={"reps": 5}).status_code == 404

    added_set = client.post(
        "/api/workout-exercises/%d/sets" % exercise["id"], json={"weight": 65, "reps": 5})
    assert added_set.status_code == 200
    sets = added_set.get_json()["exercises"][0]["sets"]
    assert len(sets) == 4 and sets[-1]["weight"] == 65
    new_set_id = sets[-1]["id"]
    removed_set = client.delete("/api/workout-sets/%d" % new_set_id)
    assert removed_set.status_code == 200
    assert len(removed_set.get_json()["exercises"][0]["sets"]) == 3

    # add and reorder exercises
    added_ex = client.post("/api/workouts/%d/exercises" % workout["id"],
                           json={"exercise_id": "pull_up"})
    assert added_ex.status_code == 200
    second_ex = added_ex.get_json()["exercises"][1]
    reordered = client.post(
        "/api/workouts/%d/exercises/reorder" % workout["id"],
        json={"order": [second_ex["id"], exercise["id"]]})
    assert [e["id"] for e in reordered.get_json()["exercises"]] == [second_ex["id"], exercise["id"]]
    bad_ex = client.post("/api/workouts/%d/exercises" % workout["id"],
                         json={"exercise_id": "nope"})
    assert bad_ex.status_code == 422

    renamed = client.patch("/api/workouts/%d" % workout["id"],
                           json={"name": "Push B", "notes": "good session"})
    assert renamed.status_code == 200
    assert renamed.get_json()["name"] == "Push B"

    finished = client.post("/api/workouts/%d/finish" % workout["id"])
    assert finished.status_code == 200
    finished_body = finished.get_json()
    assert finished_body["active"] is False
    assert finished_body["finished_at"] is not None

    # finishing twice conflicts, but finished workouts stay editable
    assert client.post("/api/workouts/%d/finish" % workout["id"]).status_code == 409
    edited_set = client.patch("/api/workout-sets/%d" % set_id, json={"reps": 9})
    assert edited_set.status_code == 200
    push_up = next(e for e in edited_set.get_json()["exercises"]
                   if e["exercise_id"] == "push_up")
    assert push_up["sets"][0]["reps"] == 9
    edited_workout = client.patch("/api/workouts/%d" % workout["id"], json={"name": "x"})
    assert edited_workout.status_code == 200
    assert edited_workout.get_json()["name"] == "x"

    # history and delete
    history = client.get("/api/workouts").get_json()
    assert history["active"] is None
    assert history["workouts"][0]["id"] == workout["id"]
    assert client.delete("/api/workouts/%d" % workout["id"]).status_code == 204
    assert client.get("/api/workouts/%d" % workout["id"]).status_code == 404


def test_empty_workout_and_delete_unknown(client):
    started = client.post("/api/workouts", json={})
    assert started.status_code == 201
    workout = started.get_json()
    assert workout["name"] == "Workout"
    assert workout["exercises"] == []
    assert client.delete("/api/workouts/999").status_code == 404


def test_exercise_history_api(client):
    started = client.post("/api/workouts", json={}).get_json()
    workout_id = started["id"]
    workout = client.post(
        "/api/workouts/%d/exercises" % workout_id, json={"exercise_id": "push_up"}
    ).get_json()
    exercise = workout["exercises"][0]
    ids = [s["id"] for s in exercise["sets"]]
    client.patch("/api/workout-sets/%d" % ids[0],
                 json={"weight": 60, "reps": 8, "completed": True})
    client.patch("/api/workout-sets/%d" % ids[1],
                 json={"weight": 65, "reps": 6, "completed": True})
    client.patch("/api/workout-sets/%d" % ids[2], json={"weight": 100, "reps": 1})
    client.post("/api/workouts/%d/finish" % workout_id)

    response = client.get("/api/exercises/push_up/history")
    assert response.status_code == 200
    history = response.get_json()
    assert history["exercise_id"] == "push_up"
    assert len(history["sessions"]) == 1
    assert history["sessions"][0]["workout_id"] == workout_id
    assert len(history["sessions"][0]["sets"]) == 2
    assert history["prs"]["heaviest_weight"] == 65
    assert history["prs"]["best_reps"] == 8
    assert history["prs"]["best_1rm"] == round(65 * (1 + 6 / 30), 1)
    assert client.get("/api/exercises/nope/history").status_code == 404
