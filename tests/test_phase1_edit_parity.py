"""Phase 1 gap closure: notes/rest/replace in both modes, times, copy/duplicate, giant supersets."""

from datetime import datetime, timedelta

import pytest

from app.services import training
from app.services.training import ValidationError


@pytest.fixture()
def session(app):
    db_session = app.extensions["db"].session
    yield db_session
    db_session.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def _plan(client, name="Push Day"):
    response = client.post("/plans", data={"name": name})
    assert response.status_code == 302
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def _add_exercise(client, plan_id, exercise_id):
    response = client.post("/plans/%d/exercises" % plan_id,
                           data={"exercise_id": exercise_id})
    assert response.status_code == 302
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    # newest matching id
    import re
    ids = [int(x) for x in re.findall(r'data-plan-exercise="(\d+)"', body)]
    return ids[-1]


def _start(client, plan_id=None):
    response = client.post("/plans/%d/start" % plan_id) if plan_id else client.post("/workouts")
    assert response.status_code == 302
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def _workout_exercise_id(client, workout_id):
    import re
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    return [int(x) for x in re.findall(r'data-workout-exercise="(\d+)"', body)]


def test_active_and_finished_exercise_notes_rest_and_replace_pages(client):
    plan_id = _plan(client)
    ex_id = _add_exercise(client, plan_id, "push_up")
    workout_id = _start(client, plan_id)
    wex_id = _workout_exercise_id(client, workout_id)[0]

    active = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert 'action="/workout-exercises/%d"' % wex_id in active
    assert 'name="notes"' in active and 'name="rest_seconds"' in active
    assert "Replace exercise" in active

    posted = client.post("/workout-exercises/%d" % wex_id,
                         data={"notes": "slow tempo", "rest_seconds": "120"})
    assert posted.status_code == 302
    active = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "slow tempo" in active
    assert 'value="120"' in active

    set_id = int(active.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id, data={"reps": "8", "completed": "1"})
    client.post("/workouts/%d/finish" % workout_id)

    edit = client.get("/workouts/%d?edit=1" % workout_id).get_data(as_text=True)
    assert "Replace exercise" in edit
    assert "slow tempo" in edit
    assert "Update rest" in edit or "Save exercise" in edit

    # replace is available in edit mode (search + picker)
    search = client.get("/workouts/%d?edit=1&replace=%d&q=incline" % (workout_id, wex_id))
    search_body = search.get_data(as_text=True)
    assert 'action="/workouts/%d/exercises/%d/replace"' % (workout_id, wex_id) in search_body
    replaced = client.post("/workouts/%d/exercises/%d/replace" % (workout_id, wex_id),
                           data={"exercise_id": "incline_push_up"})
    assert replaced.status_code == 302
    after = client.get("/workouts/%d?edit=1" % workout_id).get_data(as_text=True)
    assert "Incline Push-Up" in after


def test_workout_times_editable_in_page_and_api(client):
    workout_id = _start(client)
    started = client.post("/workouts/%d" % workout_id, data={
        "name": "Morning",
        "notes": "fasted",
        "started_at": "2026-12-01T10:00",
    })
    assert started.status_code == 302
    page = client.get("/workouts/%d?edit=1" % workout_id).get_data(as_text=True)
    assert 'name="started_at"' in page and 'name="finished_at"' in page
    assert 'value="2026-12-01T10:00"' in page

    client.post("/workouts/%d/finish" % workout_id)
    updated = client.post("/workouts/%d" % workout_id, data={
        "name": "Morning",
        "notes": "fasted",
        "started_at": "2026-12-01T10:00",
        "finished_at": "2026-12-01T10:45",
    })
    assert updated.status_code == 302
    body = client.get("/api/workouts/%d" % workout_id).get_json()
    assert body["started_at"].startswith("2026-12-01T10:00")
    assert body["finished_at"].startswith("2026-12-01T10:45")
    assert body["stats"]["duration_seconds"] == 45 * 60

    bad = client.post("/workouts/%d" % workout_id, data={
        "name": "Morning",
        "notes": "fasted",
        "started_at": "2026-12-01T11:00",
        "finished_at": "2026-12-01T10:00",
    })
    assert bad.status_code == 400

    api_bad = client.patch("/api/workouts/%d" % workout_id, json={
        "started_at": "2026-12-01T11:00", "finished_at": "2026-12-01T10:00"})
    assert api_bad.status_code == 422


def test_plan_add_set_form_is_tracking_aware_with_type_rpe(client):
    plan_id = _plan(client, "Core")
    plank_id = _add_exercise(client, plan_id, "plank")
    push_id = _add_exercise(client, plan_id, "push_up")

    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    # duration exercises don't show a kg target field
    plank_block = body.split('data-plan-exercise="%d"' % plank_id)[1]
    plank_block = plank_block.split('data-plan-exercise="')[0]
    assert 'name="weight"' not in plank_block
    assert "seconds" in plank_block
    assert 'name="set_type"' in plank_block and 'name="rpe"' in plank_block
    # the add-set form has set type + RPE + tracking-aware labels
    push_block = body.split('data-plan-exercise="%d"' % push_id)[1]
    add_form = push_block.split("add-set-form")[1] if "add-set-form" in push_block else ""
    assert add_form, "missing add-set form"
    assert 'name="set_type"' in add_form
    assert 'name="rpe"' in add_form

    added = client.post("/plan-exercises/%d/sets" % plank_id, data={
        "reps_min": "30", "reps_max": "60", "set_type": "amrap", "rpe": "8"})
    assert added.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    plank = [e for e in plan["exercises"] if e["id"] == plank_id][0]
    last = plank["sets"][-1]
    assert last["reps_min"] == 30 and last["reps_max"] == 60
    assert last["set_type"] == "amrap" and last["rpe"] == 8.0


def test_duplicate_plan_exercise_service_and_page(client, session, catalogue):
    plan_id = _plan(client)
    first_id = _add_exercise(client, plan_id, "push_up")
    second_id = _add_exercise(client, plan_id, "db_row")
    # group first + second and adjust first sets
    client.post("/plan-exercises/%d/superset" % first_id)
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Duplicate exercise" in body
    set_id = int(body.split('data-plan-set-id="')[1].split('"')[0])
    client.post("/plan-sets/%d" % set_id, data={
        "reps_min": "5", "reps_max": "7", "weight": "40", "set_type": "drop", "rpe": "9"})

    duplicated = client.post("/plan-exercises/%d/duplicate" % first_id)
    assert duplicated.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    ids = [e["id"] for e in plan["exercises"]]
    assert ids[0] == first_id and ids[2] == second_id
    copy = plan["exercises"][1]
    assert copy["exercise_id"] == "push_up"
    assert copy["notes"] == plan["exercises"][0]["notes"]
    assert copy["rest_seconds"] == plan["exercises"][0]["rest_seconds"]
    assert len(copy["sets"]) == len(plan["exercises"][0]["sets"])
    assert copy["sets"][0]["reps_min"] == 5 and copy["sets"][0]["set_type"] == "drop"
    assert copy["sets"][0]["rpe"] == 9.0
    # duplicate gets its own superset group, not the source group
    assert copy["superset_group"] is not None
    assert copy["superset_group"] != plan["exercises"][0]["superset_group"]
    assert copy["superset_label"] is not None

    api_copy = client.post("/api/plan-exercises/%d/duplicate" % second_id)
    assert api_copy.status_code == 201
    data = api_copy.get_json()
    assert len(data["exercises"]) == 4


def test_duplicate_workout_exercise_service_and_page(client):
    plan_id = _plan(client)
    _add_exercise(client, plan_id, "push_up")
    workout_id = _start(client, plan_id)
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "Duplicate exercise" in body
    wex_id = int(body.split('data-workout-exercise="')[1].split('"')[0])
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id,
                data={"weight": "60", "reps": "8", "completed": "1", "set_type": "normal"})

    dup = client.post("/workout-exercises/%d/duplicate" % wex_id)
    assert dup.status_code == 302
    data = client.get("/api/workouts/%d" % workout_id).get_json()
    assert len(data["exercises"]) == 2
    original, copy = data["exercises"]
    assert copy["id"] != original["id"]
    assert copy["exercise_id"] == "push_up"
    assert copy["sets"][0]["weight"] == 60
    assert copy["sets"][0]["completed"] is False
    assert copy["sets"][0]["reps"] is None

    api_copy = client.post("/api/workout-exercises/%d/duplicate" % wex_id)
    assert api_copy.status_code == 201
    assert len(api_copy.get_json()["exercises"]) == 3


def test_copy_plan_set_to_another_exercise(client, session, catalogue):
    plan_id = _plan(client)
    first_id = _add_exercise(client, plan_id, "push_up")
    second_id = _add_exercise(client, plan_id, "db_row")
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "/plan-sets/" in body and "/copy" in body
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    pset_id = plan["exercises"][0]["sets"][0]["id"]
    client.post("/plan-sets/%d" % pset_id, data={
        "reps_min": "6", "reps_max": "8", "weight": "45", "set_type": "failure", "rpe": "9.5"})

    before = len(plan["exercises"][1]["sets"])
    copied = client.post("/plan-sets/%d/copy" % pset_id, data={"target_exercise_id": second_id})
    assert copied.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    assert len(plan["exercises"][1]["sets"]) == before + 1
    target_set = plan["exercises"][1]["sets"][-1]
    assert target_set["reps_min"] == 6 and target_set["reps_max"] == 8
    assert target_set["weight"] == 45 and target_set["set_type"] == "failure"
    assert target_set["rpe"] == 9.5

    api_copy = client.post("/api/plan-sets/%d/copy" % pset_id,
                           json={"target_exercise_id": first_id})
    assert api_copy.status_code == 200
    # cannot copy into another plan
    other_plan = _plan(client, "Other")
    other_ex = _add_exercise(client, other_plan, "bodyweight_squat")
    bad = client.post("/api/plan-sets/%d/copy" % pset_id,
                      json={"target_exercise_id": other_ex})
    assert bad.status_code == 422


def test_copy_workout_set_to_another_exercise(client):
    workout_id = _start(client)
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "push_up"})
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "incline_push_up"})
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "/workout-sets/" in body and "/copy" in body
    data = client.get("/api/workouts/%d" % workout_id).get_json()
    first, second = data["exercises"]
    set_id = first["sets"][0]["id"]
    client.post("/workout-sets/%d" % set_id,
                data={"weight": "70", "reps": "5", "completed": "1", "rpe": "9"})
    copied = client.post("/workout-sets/%d/copy" % set_id,
                         data={"target_exercise_id": second["id"]})
    assert copied.status_code == 302
    data = client.get("/api/workouts/%d" % workout_id).get_json()
    target = data["exercises"][1]["sets"][-1]
    assert target["weight"] == 70 and target["reps"] == 5
    assert target["rpe"] == 9 and target["completed"] is False
    assert target["id"] != set_id


def test_giant_superset_labels_leave_and_group_moves(client, session, catalogue):
    plan_id = _plan(client)
    ids = [_add_exercise(client, plan_id, ex) for ex in
           ("bodyweight_squat", "push_up", "db_row", "plank")]
    # toggle first -> joins second
    client.post("/plan-exercises/%d/superset" % ids[0])
    # toggle grouped second -> adds third to same group (A1/A2/A3)
    client.post("/plan-exercises/%d/superset" % ids[1])
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    labels = [(e["superset_label"], e["superset_group"]) for e in plan["exercises"]]
    assert labels[0][0] == "A1" and labels[1][0] == "A2" and labels[2][0] == "A3"
    assert len({g for _, g in labels[:3]}) == 1 and labels[3][0] is None

    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Leave group" in body
    assert "/move-group" in body

    # leave third -> group shrinks but first two keep group
    left = client.post("/plan-exercises/%d/superset" % ids[2], data={"action": "leave"})
    assert left.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    assert plan["exercises"][2]["superset_group"] is None
    assert plan["exercises"][0]["superset_group"] == plan["exercises"][1]["superset_group"]

    # group [ids0, ids1] moves down past plank (ids2, ids3 order [0,1,2,3])
    moved = client.post("/plan-exercises/%d/move-group?direction=1" % ids[0])
    assert moved.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    order = [e["id"] for e in plan["exercises"]]
    assert order == [ids[2], ids[0], ids[1], ids[3]]
    assert plan["exercises"][1]["superset_group"] == plan["exercises"][2]["superset_group"]
    assert plan["exercises"][1]["superset_group"] is not None

    # move group back up
    moved_up = client.post("/plan-exercises/%d/move-group?direction=-1" % ids[0])
    assert moved_up.status_code == 302
    plan = client.get("/api/plans/%d" % plan_id).get_json()
    assert [e["id"] for e in plan["exercises"]] == [ids[0], ids[1], ids[2], ids[3]]

    # API superset actions
    api = client.post("/api/plan-exercises/%d/superset" % ids[1], json={"action": "leave"})
    assert api.status_code == 200
    plan = api.get_json()
    assert plan["exercises"][1]["superset_group"] is None
    # lone remaining member is normalised out
    assert plan["exercises"][0]["superset_group"] is None
    api_move = client.post("/api/plan-exercises/%d/superset/move" % ids[0], json={"direction": 1})
    assert api_move.status_code == 200


def test_workout_superset_actions_and_group_move(client):
    workout_id = _start(client)
    for ex in ("push_up", "db_row", "plank"):
        client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": ex})
    data = client.get("/api/workouts/%d" % workout_id).get_json()
    ids = [e["id"] for e in data["exercises"]]
    api = client.post("/api/workout-exercises/%d/superset" % ids[0], json={"action": "add_next"})
    assert api.status_code == 200
    api = client.post("/api/workout-exercises/%d/superset" % ids[1], json={"action": "add_next"})
    assert api.status_code == 200
    data = api.get_json()
    assert [e["superset_label"] for e in data["exercises"]][:3] == ["A1", "A2", "A3"]
    # the group spans the whole workout: moving it is a no-op
    moved = client.post("/api/workout-exercises/%d/superset/move" % ids[0], json={"direction": 1})
    assert moved.status_code == 200
    assert [e["id"] for e in moved.get_json()["exercises"]] == [ids[0], ids[1], ids[2]]
    left = client.post("/workout-exercises/%d/superset" % ids[0], data={"action": "leave"})
    assert left.status_code == 302
    data = client.get("/api/workouts/%d" % workout_id).get_json()
    assert data["exercises"][0]["superset_group"] is None
    assert data["exercises"][1]["superset_group"] == data["exercises"][2]["superset_group"]
