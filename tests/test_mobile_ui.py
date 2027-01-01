"""Mobile touch targets and the phone set-row layout."""

import re


def _css(client):
    return client.get("/static/css/app.css").get_data(as_text=True)


def _rule_has(css, selector_part, needle):
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if selector_part in match.group(1) and needle in match.group(2):
            return True
    return False


def test_header_icon_buttons_and_calendar_days_are_44px(client):
    css = _css(client)
    assert _rule_has(css, ".icon-btn", "width: 44px")
    assert _rule_has(css, ".icon-btn", "height: 44px")
    assert _rule_has(css, ".calendar-day", "min-height: 44px")


def test_phone_media_block_raises_compact_targets_to_44px(client):
    css = _css(client)
    assert "@media (max-width: 620px)" in css
    assert _rule_has(css, ".button.tiny", "min-height: 44px")
    assert _rule_has(css, ".button.mini", "min-height: 44px")
    assert _rule_has(css, ".brand", "min-height: 44px")
    assert _rule_has(css, ".set-editor .set-row .button.tiny", "min-height: 44px")
    assert _rule_has(css, ".button.icon-btn", "width: 44px")
    assert _rule_has(css, ".preview-btn", "min-height: 44px")
    assert _rule_has(css, ".exercise-preview summary", "min-height: 44px")
    assert _rule_has(css, ".set-tools .type-field select", "min-height: 44px")
    assert _rule_has(css, ".chart-controls select", "min-height: 44px")
    assert _rule_has(css, ".copy-box select", "min-height: 44px")


def test_phone_set_row_layout_rules_exist(client):
    css = _css(client)
    assert ".workout-set-row" in css
    assert ".plan-set-row" in css
    # workout phone grid places save + done on the second line
    assert _rule_has(css, ".workout-set-row form.js-set-form", "grid-template-areas")
    assert _rule_has(css, ".plan-set-row", "flex")


def _welcome(client):
    client.post("/welcome", data={"skip": "1"})


def _start_workout(client):
    response = client.post("/workouts")
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def test_phone_shell_hides_desktop_only_header_controls(client):
    _welcome(client)
    css = _css(client)
    assert _rule_has(css, ".who", "display: none")
    assert _rule_has(css, "#theme-toggle", "display: none")
    assert _rule_has(css, ".logout-form", "display: none")
    assert _rule_has(css, ".mobile-hide", "display: none")
    assert _rule_has(css, ".foot", "display: none")
    body = client.get("/").get_data(as_text=True)
    assert 'class="who"' in body
    assert 'id="theme-toggle"' in body
    assert 'class="logout-form"' in body


def test_settings_page_has_logout_for_phones(client):
    _welcome(client)
    body = client.get("/settings").get_data(as_text=True)
    assert 'class="panel stack account-panel"' in body
    account = body.split('account-panel')[1]
    assert 'action="/logout"' in account
    assert "Log out" in account


def test_ios_viewport_safe_areas_and_touch_hover(client):
    css = _css(client)
    assert "100dvh" in css
    assert _rule_has(css, ".preview-dialog-actions", "env(safe-area-inset-bottom)")
    assert _rule_has(css, ".confirm-dialog-actions", "env(safe-area-inset-bottom)")
    assert "dvh" in css
    assert "@media (hover: none)" in css


def test_active_workout_hides_tabbar_and_rest_timer_clears_safe_area(client):
    _welcome(client)
    workout_id = _start_workout(client)
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert 'data-tabbar="hidden"' in body
    css = _css(client)
    assert _rule_has(css, 'body[data-tabbar="hidden"] .tabbar', "display: none")
    assert _rule_has(css, ".rest-timer", "env(safe-area-inset-bottom)")
    # the tab bar stays in the DOM for non-focus pages
    assert 'class="tabbar"' in client.get("/").get_data(as_text=True)


def test_workout_secondary_actions_live_in_disclosures(client):
    _welcome(client)
    workout_id = _start_workout(client)
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "push_up"})
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "db_row"})
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert '<details class="exercise-menu">' in body
    exercise_menu = body.split('<details class="exercise-menu">')[1].split("</details>")[0]
    assert "Superset" in exercise_menu
    assert "Duplicate exercise" in exercise_menu
    assert "Remove" in exercise_menu
    assert '<details class="set-more">' in body
    set_more = body.split('<details class="set-more">')[1].split("</details>")[0]
    assert 'name="set_type"' in set_more
    assert "Duplicate set" in set_more
    assert "Copy set" in body
    assert '<details class="add-set"' in body
    add_set = body.split('<details class="add-set"')[1]
    assert "add-set-form" in add_set[:600]
    assert '<details class="panel details-panel calculator-panel"' in body
    css = _css(client)
    assert ".set-type-badge" in css
    assert not _rule_has(css, ".workout-set-row .set-type-badge", "display: none")


def test_workout_pickers_are_compact_on_phones(client):
    _welcome(client)
    workout_id = _start_workout(client)
    client.post("/workouts/%d/exercises" % workout_id, data={"exercise_id": "push_up"})
    body = client.get("/workouts/%d?q=pistol" % workout_id).get_data(as_text=True)
    assert 'class="exercise-preview"' in body
    css = _css(client)
    assert _rule_has(css, ".picker-thumb", "width: 56px")
    assert _rule_has(css, ".picker-info .chips", "display: none")
    assert _rule_has(css, ".cue-snippet", "display: none")
    assert _rule_has(css, ".picker-add", "width: auto")


def test_phone_hides_previous_chip_row_and_uses_placeholders(client):
    _welcome(client)
    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].rstrip("/").split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    first = client.post("/plans/%d/start" % plan_id)
    first_id = int(first.headers["Location"].rstrip("/").split("/")[-1])
    body = client.get("/workouts/%d" % first_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id,
                data={"weight": "50", "reps": "10", "completed": "1"})
    client.post("/workouts/%d/finish" % first_id)
    second = client.post("/plans/%d/start" % plan_id)
    second_id = int(second.headers["Location"].rstrip("/").split("/")[-1])
    page = client.get("/workouts/%d" % second_id).get_data(as_text=True)
    assert 'placeholder="50"' in page
    assert 'placeholder="10"' in page
    css = _css(client)
    assert _rule_has(css, ".per-set-previous", "display: none")


def test_catalogue_filters_collapse_and_cards_compact(client):
    _welcome(client)
    body = client.get("/exercises").get_data(as_text=True)
    assert '<details class="filters-more"' in body
    filters = body.split('<details class="filters-more"')[1].split("</details>")[0]
    assert 'name="muscle"' in filters and 'name="equipment"' in filters
    assert 'name="level"' in filters and 'name="favorites"' in filters
    assert 'name="q"' in body.split('<details class="filters-more"')[0]
    assert 'class="button ghost mobile-hide"' in body  # Plans duplicate in page head
    summary = body.split('<details class="filters-more"')[1].split('</summary>')[0]
    assert 'badge' not in summary


def test_catalogue_shows_active_filter_count(client):
    _welcome(client)
    body = client.get("/exercises?muscle=chest&home=1").get_data(as_text=True)
    summary = body.split('class="filters-more"')[1].split('</summary>')[0]
    assert 'open' in body.split('<details class="filters-more"')[1][:120]
    assert 'badge accent' in summary
    assert '>2<' in summary
    css = _css(client)
    assert _rule_has(css, ".exercise-grid", "repeat(2")
    assert _rule_has(css, ".filters-extra", "grid-template-columns")


def test_plans_and_history_collapse_secondary_sections(client):
    _welcome(client)
    plans = client.get("/plans").get_data(as_text=True)
    assert '<details class="starter-plans"' in plans
    assert 'class="button ghost mobile-hide"' in plans  # History duplicate
    assert "Starter plans" in plans
    history = client.get("/workouts").get_data(as_text=True)
    assert '<details class="filters-more"' in history
    extra = history.split('<details class="filters-more"')[1].split("</details>")[0]
    assert 'name="plan_id"' in extra and 'name="from"' in extra
    assert 'name="q"' in history.split('<details class="filters-more"')[0]


def test_plan_editor_actions_and_sets_collapse(client):
    _welcome(client)
    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].rstrip("/").split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "db_row"})
    body = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert '<details class="exercise-menu">' in body
    menu = body.split('<details class="exercise-menu">')[1].split("</details>")[0]
    assert "Superset" in menu and "Duplicate exercise" in menu
    assert '<details class="set-more">' in body
    set_more = body.split('<details class="set-more">')[1].split("</details>")[0]
    assert 'name="set_type"' in set_more and 'name="per_side"' in set_more
    assert '<details class="add-set"' in body
    assert "add-set-form" in body.split('<details class="add-set"')[1][:600]
    assert '<details class="plan-menu">' in body
    plan_menu = body.split('<details class="plan-menu">')[1].split("</details>")[0]
    assert "Duplicate plan" in plan_menu and "Delete plan" in plan_menu
    assert "Start workout" in body.split('<details class="plan-menu">')[0]


def test_program_day_edit_form_collapses(client):
    _welcome(client)
    created = client.post("/programs", data={
        "name": "Block", "weeks": "1", "days_per_week": "1", "goal": "strength",
        "start_date": "2026-12-07"})
    program_id = int(created.headers["Location"].split("/")[-1])
    body = client.get("/programs/%d" % program_id).get_data(as_text=True)
    assert '<details class="day-edit">' in body
    day_edit = body.split('<details class="day-edit">')[1].split("</details>")[0]
    assert 'name="plan_id"' in day_edit and 'name="title"' in day_edit
    assert "Reschedule" in body
    css = _css(client)
    assert _rule_has(css, ".day-edit > summary", "min-height")


def test_home_hides_duplicate_hero_actions_and_compacts_stats(client):
    _welcome(client)
    body = client.get("/").get_data(as_text=True)
    hero = body.split('<section class="hero">')[1].split("</section>")[0]
    assert 'class="button" href="/exercises"' in hero
    assert 'class="button secondary mobile-hide" href="/plans"' in hero
    assert 'class="button ghost mobile-hide" href="/progress"' in hero
    assert 'install-hint mobile-hide' in body
    css = _css(client)
    assert _rule_has(css, ".stats", "repeat(2")
    assert _rule_has(css, ".stat-icon", "display: none")


def test_progress_hides_settings_button_and_collapses_month_list(client):
    _welcome(client)
    body = client.get("/progress").get_data(as_text=True)
    assert 'class="button ghost mobile-hide"' in body
    assert '<details class="month-list">' in body
    month_list = body.split('<details class="month-list">')[1].split("</summary>")[0]
    assert "Workouts this month" in month_list
    css = _css(client)
    assert _rule_has(css, ".month-list > summary", "min-height")


def test_finished_workout_table_hides_unused_columns_and_scrolls_in_wrap(client):
    _welcome(client)
    plan_id = int(client.post("/plans", data={"name": "Push"}).headers["Location"].rstrip("/").split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    started = client.post("/plans/%d/start" % plan_id)
    workout_id = int(started.headers["Location"].rstrip("/").split("/")[-1])
    body = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    set_id = int(body.split('data-set-id="')[1].split('"')[0])
    client.post("/workout-sets/%d" % set_id, data={"weight": "50", "reps": "10", "completed": "1"})
    client.post("/workouts/%d/finish" % workout_id)
    page = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert '<div class="table-wrap">' in page
    table = page.split('<table class="sets compact">')[1].split("</table>")[0]
    assert "<th>Weight</th>" in table and "<th>Reps</th>" in table
    assert "<th>Duration</th>" not in table and "<th>Distance</th>" not in table
    assert "<th>RPE</th>" in table


def test_set_rows_carry_mobile_layout_classes(client):
    plan_id = int(client.post("/plans", data={"name": "Push"})
                  .headers["Location"].rstrip("/").split("/")[-1])
    client.post("/plans/%d/exercises" % plan_id, data={"exercise_id": "push_up"})
    plan_edit = client.get("/plans/%d" % plan_id).get_data(as_text=True)
    assert "plan-set-row" in plan_edit
    assert "data-plan-set-id" in plan_edit

    workout_id = int(client.post("/workouts")
                     .headers["Location"].rstrip("/").split("/")[-1])
    client.post("/workouts/%d/exercises" % workout_id,
                data={"exercise_id": "push_up"})
    workout = client.get("/workouts/%d" % workout_id).get_data(as_text=True)
    assert "workout-set-row" in workout
    assert "data-set-id" in workout
