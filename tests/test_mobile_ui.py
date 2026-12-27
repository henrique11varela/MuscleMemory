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
