"""UI shell hooks: theme toggle, styled inputs and exercise search previews."""


def _create_plan(client):
    response = client.post("/plans", data={"name": "Push"})
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def _start_workout(client):
    response = client.post("/workouts")
    return int(response.headers["Location"].rstrip("/").split("/")[-1])


def test_catalogue_search_results_offer_quick_preview(client):
    body = client.get("/exercises?q=pistol").get_data(as_text=True)
    assert "Pistol Squat" in body
    assert 'data-preview-exercise="pistol_squat"' in body
    assert 'id="preview-dialog"' in body
    assert "/media/photos/pistol_squat/start.jpg" in body or "/media/" in body


def test_plan_editor_search_shows_exercise_preview(client):
    plan_id = _create_plan(client)
    cue = client.get("/api/exercises/pistol_squat").get_json()["cues"][0]
    body = client.get("/plans/%d?q=pistol" % plan_id).get_data(as_text=True)
    assert "Pistol Squat" in body
    assert 'class="exercise-preview"' in body
    assert "<img" in body
    assert cue[:24] in body
    assert 'value="pistol_squat"' in body
    assert 'href="/exercises/pistol_squat"' in body


def test_workout_add_exercise_search_shows_exercise_preview(client):
    workout_id = _start_workout(client)
    body = client.get("/workouts/%d?q=pistol" % workout_id).get_data(as_text=True)
    assert "Pistol Squat" in body
    assert 'class="exercise-preview"' in body
    assert "<img" in body
    assert 'value="pistol_squat"' in body


def test_shell_has_theme_toggle_and_mobile_nav(client):
    client.post("/welcome", data={"skip": "1"})
    body = client.get("/").get_data(as_text=True)
    assert 'id="theme-toggle"' in body
    assert 'class="tabbar"' in body
    assert 'data-theme' in body


def test_stylesheet_defines_focus_and_input_styles(client):
    css = client.get("/static/css/app.css").get_data(as_text=True)
    assert ":focus-visible" in css
    assert "input" in css and "select" in css and "textarea" in css
    assert "--field-bg" in css


def test_settings_icon_is_a_cog_not_a_sun():
    import pathlib
    import re

    text = pathlib.Path("app/templates/_icons.html").read_text(encoding="utf-8")

    def block(name):
        pattern = r'\{%- elif name == "' + name + r'" -%\}\n(.*?)\n\{%-'
        match = re.search(pattern, text, re.S)
        assert match, name
        return match.group(1)

    settings = block("settings")
    sun = block("sun")
    assert settings != sun
    assert "M12 2.8v2.4" not in settings  # old sun-ray glyph
    assert "<path" in settings  # geared outline
