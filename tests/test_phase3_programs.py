"""Phase 3 gap closure: weekday schedules, overrides/skip, linked completion, calendar, generator."""

from datetime import date, datetime

import pytest

from app.services import plan_generator, progress, programs, training
from app.services.training import ValidationError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    yield s
    s.remove()


@pytest.fixture()
def catalogue(app):
    return app.extensions["catalogue"]


def test_weekday_schedule_and_legacy_fallback(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    program = programs.create_program(
        session, "Block", weeks=2, days_per_week=3, start_date="2026-12-07")
    session.commit()
    assert program.schedule_days == [0, 2, 4]  # Mon/Wed/Fri
    assert programs.scheduled_date(program, 0, 0) == date(2026, 12, 7)
    assert programs.scheduled_date(program, 0, 1) == date(2026, 12, 9)
    assert programs.scheduled_date(program, 0, 2) == date(2026, 12, 11)
    assert programs.scheduled_date(program, 1, 2) == date(2026, 12, 18)

    legacy = programs.create_program(
        session, "Legacy", weeks=2, days_per_week=3,
        start_date="2026-12-07", schedule_days=None)
    session.commit()
    assert legacy.schedule_days is None
    assert programs.scheduled_date(legacy, 0, 0) == date(2026, 12, 7)
    assert programs.scheduled_date(legacy, 1, 2) == date(2026, 12, 16)

    custom = programs.create_program(
        session, "Custom", weeks=1, days_per_week=3,
        start_date="2026-12-07", schedule_days=[1, 3, 5])
    session.commit()
    assert programs.scheduled_date(custom, 0, 0) == date(2026, 12, 8)
    assert programs.scheduled_date(custom, 0, 2) == date(2026, 12, 12)

    with pytest.raises(ValidationError):
        programs.create_program(session, "Bad", weeks=1, days_per_week=2,
                                schedule_days=[0])
    with pytest.raises(ValidationError):
        programs.create_program(session, "Bad", weeks=1, days_per_week=2,
                                schedule_days=[0, 9])


def test_update_program_resizes_and_preserves_assignments(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    program = programs.create_program(
        session, "Block", weeks=2, days_per_week=2, start_date="2026-12-07")
    session.commit()
    programs.set_program_day(session, program.id, 0, 0, plan_id=plan.id, title="Day A")
    programs.set_program_day(session, program.id, 1, 1, plan_id=plan.id, title="Day D")
    session.commit()

    updated = programs.update_program(
        session, program.id, weeks=3, days_per_week=3,
        schedule_days=[0, 2, 4], name="Big Block")
    session.commit()
    assert updated.weeks == 3 and updated.days_per_week == 3
    assert updated.schedule_days == [0, 2, 4]
    assert len(updated.days) == 9
    day_a = programs._day(updated, 0, 0)
    day_d = programs._day(updated, 1, 1)
    assert day_a.title == "Day A" and day_a.plan_id == plan.id
    assert day_d.title == "Day D" and day_d.plan_id == plan.id
    with pytest.raises(ValidationError):
        programs.update_program(session, program.id, days_per_week=3,
                                schedule_days=[0, 2])

    shrunk = programs.update_program(
        session, program.id, weeks=1, days_per_week=2, schedule_days=[0, 3])
    session.commit()
    assert shrunk.weeks == 1 and shrunk.days_per_week == 2
    assert len(shrunk.days) == 2
    kept = programs._day(shrunk, 0, 0)
    assert kept.title == "Day A" and kept.plan_id == plan.id
    assert programs._day(shrunk, 1, 1) is None


def test_program_day_override_skip_reset_and_today(session, catalogue):
    plan = training.create_plan(session, "Push")
    session.commit()
    program = programs.create_program(
        session, "Block", weeks=1, days_per_week=1, start_date="2026-12-07")
    session.commit()
    day = programs.set_program_day(session, program.id, 0, 0, plan_id=plan.id,
                                   title="Push A")
    session.commit()
    assert programs.scheduled_date(program, 0, 0) == date(2026, 12, 7)

    programs.set_program_day(session, program.id, 0, 0,
                             override_date="2026-12-10", skipped=True)
    session.commit()
    assert programs.scheduled_date(program, 0, 0) == date(2026, 12, 10)
    state = programs.program_progress(session, program, today=date(2026, 12, 10))
    entry = state["entries"][0]
    assert entry["scheduled_date"] == "2026-12-10"
    assert entry["override_date"] == "2026-12-10"
    assert entry["skipped"] is True
    assert entry["is_today"] is True
    assert entry["day_id"] == day.id
    schedule = programs.today_schedule(session, today=date(2026, 12, 10),
                                      catalogue=catalogue)
    assert schedule[0]["day_id"] == day.id and schedule[0]["skipped"] is True
    assert schedule[0]["scheduled_date"] == "2026-12-10"

    programs.set_program_day(session, program.id, 0, 0,
                             override_date=None, skipped=False)
    session.commit()
    assert programs.scheduled_date(program, 0, 0) == date(2026, 12, 7)
    entry = programs.program_progress(
        session, program, today=date(2026, 12, 7))["entries"][0]
    assert entry["override_date"] is None and entry["skipped"] is False


def test_linked_program_day_completion_for_late_workout(client, session, catalogue):
    plan = training.create_plan(session, "Push")
    session.flush()
    training.add_plan_exercise(session, plan.id, "push_up", catalogue)
    session.commit()
    program = programs.create_program(
        session, "Block", weeks=1, days_per_week=1, start_date="2026-12-07")
    session.commit()
    day = programs.set_program_day(session, program.id, 0, 0,
                                   plan_id=plan.id, title="Push A")
    session.commit()
    session.remove()

    started = client.post("/plans/%d/start" % plan.id,
                          data={"program_day_id": str(day.id)})
    assert started.status_code == 302
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id, data={"reps": "8", "completed": "1"})
    client.post("/workouts/%d/finish" % workout_id)
    # move the finished workout to a late date (no longer the scheduled day)
    client.post("/workouts/%d" % workout_id, data={
        "name": "Push A", "started_at": "2026-12-12T10:00",
        "finished_at": "2026-12-12T11:00"})
    payload = client.get("/api/workouts/%d" % workout_id).get_json()
    assert payload["program_day_id"] == day.id

    progress_data = client.get("/api/programs/%d/progress" % program.id).get_json()
    assert progress_data["entries"][0]["completed"] is True
    assert progress_data["entries"][0]["scheduled_date"] == "2026-12-07"

    # fallback: an unlinked workout with the same plan on the scheduled date still counts
    second = programs.create_program(
        session, "Block 2", weeks=1, days_per_week=1, start_date="2026-12-07")
    session.commit()
    day2 = programs.set_program_day(session, second.id, 0, 0,
                                    plan_id=plan.id, title="Push B")
    session.commit()
    started = client.post("/plans/%d/start" % plan.id)
    wid2 = int(started.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d" % wid2, data={
        "name": "Push B", "started_at": "2026-12-07T10:00",
        "finished_at": "2026-12-07T11:00"})
    # need finished_at: delete active workout? finish via finish endpoint uses now,
    # so use service to create finished fallback workout directly.
    client.post("/workouts/%d/finish" % wid2)
    client.post("/workouts/%d" % wid2, data={
        "name": "Push B", "started_at": "2026-12-07T10:00",
        "finished_at": "2026-12-07T11:00"})
    state = client.get("/api/programs/%d/progress" % second.id).get_json()
    assert state["entries"][0]["completed"] is True


def test_program_pages_schedule_controls_and_start_link(client):
    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].split("/")[-1])
    created = client.post("/programs", data={
        "name": "Block", "weeks": "2", "days_per_week": "3", "goal": "strength",
        "start_date": "2026-12-07", "schedule_days": ["0", "2", "4"]})
    assert created.status_code == 302
    program_id = int(created.headers["Location"].split("/")[-1])
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert 'name="weeks"' in body and 'name="days_per_week"' in body
    assert 'name="schedule_days"' in body
    assert "2026-12-09" in body  # Wednesday of week 1
    assert "Skip" in body and "Reschedule" in body

    assigned = client.post("/programs/%d/days" % program_id, data={
        "week_index": "0", "day_index": "0", "plan_id": str(plan_id),
        "title": "Push A"})
    assert assigned.status_code == 302
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert 'name="program_day_id"' in body
    data = client.get("/api/programs/%d" % program_id).get_json()
    day = data["days"][0]
    assert day["scheduled_date"] == "2026-12-07"

    moved = client.post("/programs/%d/days/schedule" % program_id, data={
        "week_index": "0", "day_index": "0", "override_date": "2026-12-10",
        "skipped": "1"})
    assert moved.status_code == 302
    data = client.get("/api/programs/%d" % program_id).get_json()
    day = data["days"][0]
    assert day["override_date"] == "2026-12-10"
    assert day["scheduled_date"] == "2026-12-10"
    assert day["skipped"] is True
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert "Skipped" in body

    reset = client.post("/programs/%d/days/schedule" % program_id, data={
        "week_index": "0", "day_index": "0", "reset": "1"})
    assert reset.status_code == 302
    data = client.get("/api/programs/%d" % program_id).get_json()
    assert data["days"][0]["scheduled_date"] == "2026-12-07"
    assert data["days"][0]["skipped"] is False

    updated = client.post("/programs/%d" % program_id, data={
        "name": "Block", "weeks": "1", "days_per_week": "2", "goal": "strength",
        "start_date": "2026-12-07", "schedule_days": ["1", "4"]})
    assert updated.status_code == 302
    data = client.get("/api/programs/%d" % program_id).get_json()
    assert data["weeks"] == 1 and data["days_per_week"] == 2
    assert data["schedule_days"] == [1, 4]
    assert len(data["days"]) == 2
    assert data["days"][0]["title"] == "Push A"
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert "2026-12-08" in body and "2026-12-11" in body


def test_calendar_planned_days_and_day_filter(client):
    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].split("/")[-1])
    program_id = int(client.post("/programs", data={
        "name": "Block", "weeks": "2", "days_per_week": "1", "goal": "strength",
        "start_date": "2026-12-07", "schedule_days": ["0"]}).headers["Location"].split("/")[-1])
    client.post("/programs/%d/days" % program_id, data={
        "week_index": "0", "day_index": "0", "plan_id": str(plan_id), "title": "Push A"})
    client.post("/programs/%d/days" % program_id, data={
        "week_index": "1", "day_index": "0", "plan_id": str(plan_id), "title": "Push A"})
    client.post("/programs/%d/days/schedule" % program_id, data={
        "week_index": "1", "day_index": "0", "override_date": "2026-12-14",
        "skipped": "1"})

    started = client.post("/plans/%d/start" % plan_id)
    wid = int(started.headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d/exercises" % wid, data={"exercise_id": "push_up"})
    client.post("/workouts/%d/finish" % wid)
    client.post("/workouts/%d" % wid, data={
        "name": "Push A", "started_at": "2026-12-07T10:00",
        "finished_at": "2026-12-07T11:00"})

    calendar = client.get("/api/progress/calendar?year=2026&month=12").get_json()
    day7 = next(d for d in calendar["days"] if d["day"] == 7)
    assert day7["planned"][0]["title"] == "Push A"
    assert day7["planned"][0]["completed"] is True
    assert day7["planned"][0]["skipped"] is False
    assert day7["planned"][0]["plan_id"] == plan_id
    day14 = next(d for d in calendar["days"] if d["day"] == 14)
    assert day14["planned"][0]["skipped"] is True
    assert day14["planned"][0]["completed"] is False

    page = client.get("/progress?year=2026&month=12&day=2026-12-07").get_data(as_text=True)
    assert 'href="/progress?year=2026&month=12&days=90&day=2026-12-07"' in page
    assert "Day details" in page
    day_details = page.split("Day details")[1].split("</section>")[0]
    assert "Push A" in day_details
    assert "/workouts/%d" % wid in day_details
    skipped_page = client.get(
        "/progress?year=2026&month=12&day=2026-12-14").get_data(as_text=True)
    detail14 = skipped_page.split("Day details")[1].split("</section>")[0]
    assert "Skipped" in detail14


def test_generator_schedule_days_and_save(client, session, catalogue):
    generated = plan_generator.generate_program(catalogue, days_per_week=3,
                                                goal="hypertrophy", home_only=True)
    assert generated["schedule_days"] == [0, 2, 4]
    custom = plan_generator.generate_program(
        catalogue, days_per_week=3, goal="hypertrophy", home_only=True,
        schedule_days=[1, 3, 5])
    assert custom["schedule_days"] == [1, 3, 5]
    with pytest.raises(ValidationError):
        plan_generator.generate_program(catalogue, days_per_week=3,
                                        schedule_days=[0, 1])
    program = plan_generator.create_program_from_generated(
        session, generated, catalogue, start_date="2026-12-07")
    session.commit()
    assert program.schedule_days == [0, 2, 4]
    assert programs.scheduled_date(program, 0, 1) == date(2026, 12, 9)
    session.remove()

    preview = client.get(
        "/programs/generate?preview=1&days_per_week=3&goal=hypertrophy&weeks=4"
        "&home_only=1&schedule_days=0&schedule_days=2&schedule_days=4")
    assert preview.status_code == 200
    pbody = preview.get_data(as_text=True)
    assert "Mon" in pbody and "Wed" in pbody and "Fri" in pbody
    saved = client.post("/programs/generate", data={
        "days_per_week": "3", "goal": "hypertrophy", "weeks": "4",
        "home_only": "1", "start_date": "2026-12-07",
        "schedule_days": ["0", "2", "4"]})
    assert saved.status_code == 302
    pid = int(saved.headers["Location"].split("/")[-1])
    data = client.get("/api/programs/%d" % pid).get_json()
    assert data["schedule_days"] == [0, 2, 4]
    assert data["days"][1]["scheduled_date"] == "2026-12-09"

    api_created = client.post("/api/programs", json={
        "name": "API Block", "weeks": 2, "days_per_week": 2,
        "start_date": "2026-12-07", "schedule_days": [1, 3]}).get_json()
    assert api_created["schedule_days"] == [1, 3]
    assert api_created["days"][1]["scheduled_date"] == "2026-12-10"
    patched = client.patch("/api/programs/%d" % api_created["id"], json={
        "weeks": 1, "days_per_week": 3, "schedule_days": [0, 2, 4]})
    assert patched.status_code == 200
    assert patched.get_json()["weeks"] == 1
    assert len(patched.get_json()["days"]) == 3
