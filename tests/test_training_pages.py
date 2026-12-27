"""Server-rendered plan and workout pages."""


def _create_plan(client, name="Push Day"):
    response = client.post("/plans", data={"name": name})
    assert response.status_code == 302
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def test_plans_page_empty_and_create(client):
    response = client.get("/plans")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Plans" in body
    assert "No plans yet" in body
    assert 'href="/workouts"' in body

    plan_id = _create_plan(client, "Push Day")
    page = client.get("/plans/%d" % plan_id)
    assert page.status_code == 200
    assert "Push Day" in page.get_data(as_text=True)


def test_blank_plan_name_shows_error(client):
    response = client.post("/plans", data={"name": "  "})
    assert response.status_code == 400
    assert "name is required" in response.get_data(as_text=True).lower()


def test_plan_editor_search_add_rename_and_sets(client):
    plan_id = _create_plan(client)

    search = client.get("/plans/%d?q=pistol" % plan_id)
    assert "Pistol Squat" in search.get_data(as_text=True)

    added = client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    assert added.status_code == 302
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Push-Up" in body
    assert "8-12" in body

    exercise_id = int(body.split('data-plan-exercise="')[1].split('"')[0])
    set_added = client.post("/plan-exercises/%d/sets" % exercise_id,
                            data={"reps_min": "5", "reps_max": "5", "weight": "40"})
    assert set_added.status_code == 302
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert 'value="40.0"' in body or 'value="40"' in body

    renamed = client.post("/plans/%d" % plan_id, data={"name": "Push A", "notes": "Chest"})
    assert renamed.status_code == 302
    assert "Push A" in client.get("/plans/%d" % plan_id).get_data(as_text=True)

    invalid = client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "nope"})
    assert invalid.status_code == 400

    duplicated = client.post("/plans/%d/duplicate" % plan_id)
    assert duplicated.status_code == 302
    plans_page = client.get("/plans").get_data(as_text=True)
    assert "Push A copy" in plans_page


def test_plan_delete(client):
    plan_id = _create_plan(client, "Temp")
    response = client.post("/plans/%d/delete" % plan_id)
    assert response.status_code == 302
    assert "No plans yet" in client.get("/plans").get_data(as_text=True)
    assert client.get("/plans/%d" % plan_id).status_code == 404


def test_start_workout_and_log_sets_without_js(client):
    plan_id = _create_plan(client, "Push Day")
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    started = client.post("/plans/%d/start" % plan_id)
    assert started.status_code == 302
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])

    page = client.get("/workouts/%d" % workout_id)
    assert page.status_code == 200
    body = page.get_data(as_text=True)
    assert "Push Day" in body
    assert "Push-Up" in body
    assert 'name="weight"' in body and 'name="reps"' in body
    assert "rest-timer" in body or "data-rest" in body
    assert "/static/js/workout.js" in body

    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    logged = client.post("/workout-sets/%d" % set_id,
                         data={"weight": "60", "reps": "8", "completed": "1"})
    assert logged.status_code == 302
    after = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert 'value="60.0"' in after or 'value="60"' in after
    assert "checked" in after

    exercise_id = int(after.split('data-workout-exercise="')[1].split('"')[0])
    extra = client.post("/workout-exercises/%d/sets" % exercise_id,
                        data={"weight": "62.5", "reps": "6"})
    assert extra.status_code == 302
    after = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert 'value="62.5"' in after

    finished = client.post("/workouts/%d/finish" % workout_id)
    assert finished.status_code == 302
    done = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "Finished" in done or "finished" in done
    assert "volume" in done.lower()
    assert 'name="weight"' not in done
    assert client.post("/workouts/%d/finish" % workout_id).status_code == 409


def test_only_one_active_workout_page_flow(client):
    plan_id = _create_plan(client, "Push")
    started = client.post("/plans/%d/start" % plan_id)
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])
    # starting another workout redirects to the active one
    again = client.post("/workouts")
    assert again.status_code == 302
    assert again.headers["Location"].endswith("/workouts/%d" % workout_id)
    history = client.get("/workouts").get_data(as_text=True)
    assert "in progress" in history.lower()
    assert "/workouts/%d" % workout_id in history


def test_workout_history_and_delete(client):
    started = client.post("/workouts")
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d/finish" % workout_id)
    history = client.get("/workouts").get_data(as_text=True)
    assert "Workout" in history
    assert "volume" in history.lower()
    deleted = client.post("/workouts/%d/delete" % workout_id)
    assert deleted.status_code == 302
    assert client.get("/workouts/%d" % workout_id).status_code == 404


def test_exercise_page_shows_history_prs_and_add_to_plan(client):
    body = client.get("/exercises/push_up").get_data(as_text=True)
    assert "Your history" in body
    assert "No finished workouts yet" in body

    plan_id = _create_plan(client, "Push")
    started = client.post("/workouts")
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])
    added = client.post("/workouts/%d/exercises" % workout_id,
                        data={"exercise_id": "push_up"})
    assert added.status_code == 302
    workout_body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    set_id = int(workout_body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id,
                data={"weight": "60", "reps": "8", "completed": "1"})
    client.post("/workouts/%d/finish" % workout_id)

    body = client.get("/exercises/push_up").get_data(as_text=True)
    assert "Personal records" in body
    assert "60" in body
    assert "Add to plan" in body
    assert "Push" in body

    added_to_plan = client.post("/plans/%d/exercises" % plan_id,
                                data={"exercise_id": "push_up", "next": "/exercises/push_up"})
    assert added_to_plan.status_code == 302


def test_missing_plan_and_workout_pages_404(client):
    assert client.get("/plans/999").status_code == 404
    assert client.get("/workouts/999").status_code == 404
    assert client.post("/plans/999/start").status_code == 404


def test_workout_page_previous_values_and_rest(client):
    plan_id = _create_plan(client, "Push")
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    first = client.post("/plans/%d/start" % plan_id)
    workout_id = int(first.headers["Location"].rstrip("/").split("/")[-1])
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id,
                data={"weight": "50", "reps": "10", "completed": "1"})
    client.post("/workouts/%d/finish" % workout_id)

    second = client.post("/plans/%d/start" % plan_id)
    second_id = int(second.headers["Location"].rstrip("/").split("/")[-1])
    page = client.get("/workouts/%d" % second_id).get_data(as_text=True)
    assert "Last time" in page
    assert "50" in page and "10" in page
    assert 'data-rest="90"' in page or "data-rest" in page


def test_service_worker_keeps_auth_pages_network_only(client):
    # Protected pages (plans/workouts/etc.) are no longer precached before
    # login: the shell is static assets only, navigations are cached on visit
    # and auth pages are network-only.
    body = client.get("/sw.js").get_data(as_text=True)
    assert "/static/js/workout.js" in body
    assert '"/login"' in body
    assert 'request.mode === "navigate"' in body


def test_navigation_has_plans_and_history(client):
    client.post("/welcome", data={"skip": "1"})
    for path in ("/", "/exercises", "/plans", "/workouts"):
        body = client.get(path).get_data(as_text=True)
        assert 'href="/plans"' in body, path
        assert 'href="/workouts"' in body, path


def test_plans_page_lists_starter_plans_with_add_buttons(client):
    client.post("/welcome", data={"skip": "1"})
    body = client.get("/plans").get_data(as_text=True)
    assert "Starter plans" in body
    for name in ("Arms", "Core", "Legs", "Full Body"):
        assert name in body
    for slug in ("arms", "core", "legs", "full_body"):
        assert 'action="/plans/templates/%s"' % slug in body


def test_add_starter_plan_from_plans_page(client):
    client.post("/welcome", data={"skip": "1"})
    response = client.post("/plans/templates/core")
    assert response.status_code == 302
    plan_id = int(response.headers["Location"].rstrip("/").split("/")[-1])
    editor = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "Core" in editor
    assert "Plank" in editor
    listing = client.get("/plans").get_data(as_text=True)
    assert 'href="/plans/%d"' % plan_id in listing


def test_add_unknown_starter_plan_is_not_found(client):
    client.post("/welcome", data={"skip": "1"})
    response = client.post("/plans/templates/nope")
    assert response.status_code == 404
