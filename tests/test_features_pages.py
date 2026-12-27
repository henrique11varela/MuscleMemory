"""Page tests for progress, measurements, settings, custom exercises, programs."""

import io
import json


def test_progress_page_renders(client):
    response = client.get("/progress")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Progress" in body
    assert "Weekly goal" in body
    assert "Workout calendar" in body
    assert "Personal records" in body
    assert "charts.js" in body
    assert 'href="/measurements"' in body


def test_measurements_page_add_and_delete(client):
    body = client.get("/measurements").get_data(as_text=True)
    assert "Measurements" in body
    assert "No measurements yet" in body
    added = client.post("/measurements", data={
        "date": "2026-12-01", "weight": "80.5", "waist": "82", "note": "test"})
    assert added.status_code == 302
    body = client.get("/measurements").get_data(as_text=True)
    assert "80.5" in body and "test" in body
    import re
    row_id = int(re.search(r'action="/measurements/(\d+)/delete"', body).group(1))
    deleted = client.post("/measurements/%d/delete" % row_id)
    assert deleted.status_code == 302
    assert "No measurements yet" in client.get("/measurements").get_data(as_text=True)


def test_settings_page_save_export_import(client):
    body = client.get("/settings").get_data(as_text=True)
    assert "Settings" in body
    assert "Download JSON backup" in body
    assert 'action="/settings/import"' in body
    saved = client.post("/settings", data={
        "section": "settings", "theme": "dark",
        "default_rest_seconds": "120", "weekly_goal": "5", "week_start": "sunday",
        "sound": "1", "bar_weight": "20", "plates": "25, 20, 15, 10, 5, 2.5, 1.25"})
    assert saved.status_code == 302
    body = client.get("/settings").get_data(as_text=True)
    assert 'value="lb"' not in body
    assert "kg" in body and "cm" in body
    invalid = client.post("/settings", data={"units": "stone"})
    assert invalid.status_code == 400
    assert "units must be kg" in invalid.get_data(as_text=True)

    exported = client.get("/settings/export")
    assert exported.status_code == 200
    payload = json.loads(exported.get_data(as_text=True))
    assert payload["settings"]["units"] == "kg"
    csv_export = client.get("/settings/export.csv")
    assert csv_export.status_code == 200 and "text/csv" in csv_export.mimetype

    imported = client.post("/settings/import", data={
        "mode": "merge", "backup_json": json.dumps(payload)})
    assert imported.status_code == 302
    bad = client.post("/settings/import", data={"mode": "merge", "backup_json": "not json"})
    assert bad.status_code == 400
    bad_data = client.post("/settings/import", data={"mode": "merge", "backup_json": "[]"})
    assert bad_data.status_code == 400


def test_custom_exercise_pages_and_favorite(client):
    body = client.get("/exercises/new").get_data(as_text=True)
    assert "New custom exercise" in body
    created = client.post("/exercises/new", data={
        "name": "Landmine Press", "pattern": "vertical_push",
        "primary_muscles": "chest, anterior_deltoid", "secondary_muscles": "triceps",
        "equipment": "barbell", "tracking": "weight_reps", "level": "intermediate",
        "mechanics": "compound", "instructions": "Press up.\nStay tall.", "notes": "Gym"})
    assert created.status_code == 302
    location = created.headers["Location"]
    assert "/exercises/custom_landmine_press" in location
    detail = client.get(location)
    assert detail.status_code == 200
    body = detail.get_data(as_text=True)
    assert "Landmine Press" in body and "Custom" in body
    assert "Press up." in body
    assert "Edit custom" in body

    listed = client.get("/exercises?q=landmine").get_data(as_text=True)
    assert "Landmine Press" in listed

    bad = client.post("/exercises/new", data={
        "name": "", "pattern": "vertical_push", "primary_muscles": ""})
    assert bad.status_code == 400

    fav = client.post("/exercises/push_up/favorite", data={"next": "/exercises/push_up"})
    assert fav.status_code == 302
    assert "Favorited" in client.get("/exercises/push_up").get_data(as_text=True)
    favorites_only = client.get("/exercises?favorites=1").get_data(as_text=True)
    assert "Push-Up" in favorites_only


def test_plan_editor_tracking_set_types_supersets(client):
    plan_id = int(client.post("/plans", data={"name": "Core"}).headers["Location"].split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "plank"})
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "plank" in body.lower()
    assert "seconds" in body
    exercise_id = int(body.split('data-plan-exercise="')[1].split('"')[0])
    added = client.post("/plan-exercises/%d/sets" % exercise_id, data={
        "reps_min": "30", "reps_max": "60", "set_type": "warmup",
        "rpe": "8", "weight": ""})
    assert added.status_code == 302
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Warmup" in body or "warmup" in body
    superset = client.post("/plan-exercises/%d/superset" % exercise_id)
    assert superset.status_code == 302
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "superset" in body.lower()


def test_workout_page_tracking_edit_repeat_save_and_calculators(client):
    # plank (duration) workout
    started = client.post("/workouts")
    workout_id = int(started.headers["Location"].split("/")[-1])
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "plank"})
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert 'name="duration_seconds"' in body
    assert "calculator-panel" in body
    assert "calc-plate-weight" in body
    assert "Superset" in body
    assert "Replace exercise" in body
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    logged = client.post("/workout-sets/%d" % set_id, data={
        "duration_seconds": "45", "completed": "1", "set_type": "normal"})
    assert logged.status_code == 302
    finished = client.post("/workouts/%d/finish" % workout_id)
    assert finished.status_code == 302
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "Finished" in body
    assert "volume" in body.lower()
    assert 'name="weight"' not in body
    assert "New personal records" in body
    assert "Repeat" in body and "Save as plan" in body
    assert "Edit workout" in body

    # edit mode shows inputs again
    edit_body = client.get("/workouts/%d?edit=1" % workout_id).get_data(as_text=True)
    assert 'name="duration_seconds"' in edit_body
    assert "Done editing" in edit_body

    # add exercise search shows preview, replace flow works
    active = client.post("/workouts")
    active_id = int(active.headers["Location"].split("/")[-1])
    client.post("/workouts/%d/exercises" % active_id, data={"exercise_id": "push_up"})
    body = client.get("/workouts/%d?q=pistol" % active_id).get_data(as_text=True)
    assert "Pistol Squat" in body and "exercise-preview" in body
    exercise_id = int(body.split('data-workout-exercise="')[1].split('"')[0])
    replaced = client.post("/workout-exercises/%d/replace" % exercise_id,
                           data={"exercise_id": "incline_push_up"})
    assert replaced.status_code == 302
    assert "Incline" in client.get("/workouts/%d" % active_id).get_data(as_text=True)

    # duplicate/move set endpoints
    body = client.get("/workouts/%d" % active_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    assert client.post("/workout-sets/%d/duplicate" % set_id).status_code == 302
    assert client.post("/workout-sets/%d/move?direction=-1" % set_id).status_code == 302

    repeated = client.post("/workouts/%d/repeat" % workout_id)
    assert repeated.status_code == 302
    saved = client.post("/workouts/%d/save-as-plan" % workout_id, data={"name": "Saved"})
    assert saved.status_code == 302


def test_programs_pages_and_generator(client):
    body = client.get("/programs").get_data(as_text=True)
    assert "Programs" in body
    assert "Generate program" in body
    created = client.post("/programs", data={
        "name": "Block", "weeks": "2", "days_per_week": "2", "goal": "strength",
        "start_date": "2026-12-07"})
    assert created.status_code == 302
    program_id = int(created.headers["Location"].split("/")[-1])
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert "Block" in body and "Week 1" in body and "Week 2" in body

    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].split("/")[-1])
    assigned = client.post("/programs/%d/days" % program_id, data={
        "week_index": "0", "day_index": "0", "plan_id": str(plan_id), "title": "Push A"})
    assert assigned.status_code == 302
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert "Push A" in body and "Start" in body

    preview = client.get("/programs/generate?preview=1&days_per_week=3&goal=hypertrophy&weeks=4&home_only=1")
    assert preview.status_code == 200
    preview_body = preview.get_data(as_text=True)
    assert "Push" in preview_body and "Pull" in preview_body and "Save program" in preview_body
    saved = client.post("/programs/generate", data={
        "days_per_week": "3", "goal": "hypertrophy", "weeks": "4",
        "home_only": "1", "start_date": "2026-12-07"})
    assert saved.status_code == 302
    assert client.post("/programs/%d/delete" % program_id).status_code == 302


def test_home_and_nav_include_new_sections(client):
    client.post("/welcome", data={"skip": "1"})
    body = client.get("/").get_data(as_text=True)
    assert 'href="/progress"' in body
    assert 'href="/programs"' in body
    assert 'href="/settings"' in body
    assert "Today’s workout" not in body  # no program scheduled yet
    sw = client.get("/sw.js").get_data(as_text=True)
    assert "/static/js/charts.js" in sw
    assert "muscle-memory-v3" in sw
