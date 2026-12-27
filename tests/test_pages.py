"""Server-rendered page tests."""

def test_home_page_renders(client):
    client.post("/welcome", data={"skip": "1"})
    response = client.get("/")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Muscle Memory" in body
    assert "/exercises" in body


def test_exercise_list_renders_entries(client):
    response = client.get("/exercises")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Push-Up" in body
    assert "Pull-Up" in body


def test_exercise_list_filters_by_query(client):
    body = client.get("/exercises?q=pistol").get_data(as_text=True)
    assert "Pistol Squat" in body
    assert "Pull-Up" not in body


def test_exercise_list_filters_by_muscle_and_level(client):
    body = client.get("/exercises?muscle=chest&level=beginner").get_data(as_text=True)
    assert "Push-Up" in body
    assert "Handstand" not in body


def test_exercise_detail_shows_media_and_cues(client):
    response = client.get("/exercises/push_up")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Push-Up" in body
    assert "media/photos/push_up/start.jpg" in body
    assert "media/diagrams/push_up.svg" in body
    assert "Elbows" in body or "elbows" in body
    assert "Regression" in body or "regressions" in body


def test_unknown_exercise_returns_404_page(client):
    response = client.get("/exercises/does_not_exist")
    assert response.status_code == 404
    assert "not found" in response.get_data(as_text=True).lower()


def test_offline_page_renders_without_the_catalogue(client):
    response = client.get("/offline")
    assert response.status_code == 200
    assert "offline" in response.get_data(as_text=True).lower()


def test_navigation_is_present_on_every_page(client):
    client.post("/welcome", data={"skip": "1"})
    for path in ("/", "/exercises", "/exercises/push_up", "/offline"):
        body = client.get(path).get_data(as_text=True)
        assert 'href="/exercises"' in body, path


def test_exercise_detail_shows_gif_photo_and_diagram(client):
    body = client.get("/exercises/band_clamshell").get_data(as_text=True)
    assert "media/gifs/band_clamshell.gif" in body
    assert "Band Clamshell animation" in body
    assert "media/photos/band_clamshell/start.jpg" in body
    assert "band hip extension variation" not in body
    assert "media/diagrams/band_clamshell.svg" in body
    assert body.index("media/gifs/band_clamshell.gif") < body.index("media/photos/band_clamshell/start.jpg")
