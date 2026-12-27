"""Media route: serving photos and diagrams safely."""


def test_diagram_is_served(client):
    response = client.get("/media/diagrams/push_up.svg")
    assert response.status_code == 200
    assert "svg" in response.mimetype


def test_gif_is_served(client):
    response = client.get("/media/gifs/push_up.gif")
    assert response.status_code == 200
    assert response.mimetype == "image/gif"
    assert "max-age" in response.headers.get("Cache-Control", "")


def test_photo_is_served(client):
    response = client.get("/media/photos/push_up/start.jpg")
    assert response.status_code == 200
    assert response.mimetype == "image/jpeg"


def test_media_is_cacheable(client):
    response = client.get("/media/diagrams/push_up.svg")
    assert "max-age" in response.headers.get("Cache-Control", "")


def test_missing_media_is_404(client):
    assert client.get("/media/diagrams/nope.svg").status_code == 404


def test_path_traversal_is_refused(client):
    for attempt in ("/media/%2e%2e/pyproject.toml",
                    "/media/diagrams/%2e%2e/%2e%2e/pyproject.toml",
                    "/media/..%2fpyproject.toml"):
        response = client.get(attempt)
        assert response.status_code in (403, 404), attempt


def test_non_media_file_in_media_dir_is_not_served(client):
    assert client.get("/media/../README.md").status_code in (403, 404)
