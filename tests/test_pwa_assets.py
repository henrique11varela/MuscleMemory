"""PWA assets: manifest, service worker, icons, registration."""

import json


def test_manifest_is_served_as_json(client):
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200
    assert "json" in response.mimetype
    manifest = json.loads(response.get_data(as_text=True))
    assert manifest["name"]
    assert "Muscle Memory" in manifest["name"]
    assert manifest["short_name"] == "Muscle Memory"
    assert manifest["start_url"] == "/"
    assert manifest["display"] == "standalone"
    assert manifest["theme_color"]
    assert len(manifest["icons"]) >= 2


def test_manifest_icons_exist_and_are_sized(client):
    manifest = json.loads(client.get("/manifest.webmanifest").get_data(as_text=True))
    for icon in manifest["icons"]:
        response = client.get(icon["src"])
        assert response.status_code == 200, icon["src"]
        assert response.mimetype == "image/png"
        assert icon["sizes"] and "x" in icon["sizes"]


def test_service_worker_is_served_from_the_root_scope(client):
    response = client.get("/sw.js")
    assert response.status_code == 200
    assert "javascript" in response.mimetype
    body = response.get_data(as_text=True)
    assert "caches.open" in body
    assert "/offline" in body


def test_service_worker_precaches_the_shell_and_media(client):
    body = client.get("/sw.js").get_data(as_text=True)
    for expected in ("/static/css/app.css", "/static/js/app.js", "/manifest.webmanifest"):
        assert expected in body, expected
    assert "/media/" in body


def test_service_worker_versions_its_cache(client):
    body = client.get("/sw.js").get_data(as_text=True)
    assert "CACHE_VERSION" in body
    assert "caches.delete" in body


def test_pages_register_the_service_worker_and_manifest(client):
    script = client.get("/static/js/app.js").get_data(as_text=True)
    assert "serviceWorker" in script
    assert 'register("/sw.js"' in script
    client.post("/welcome", data={"skip": "1"})
    for path in ("/", "/exercises"):
        body = client.get(path).get_data(as_text=True)
        assert 'rel="manifest"' in body, path
        assert 'src="/static/js/app.js"' in body, path
        assert 'name="theme-color"' in body, path


def test_icons_are_png_with_expected_sizes(client):
    import io
    import struct

    for path, size in (("/static/icons/icon-192.png", 192),
                       ("/static/icons/icon-512.png", 512),
                       ("/static/icons/maskable-512.png", 512)):
        response = client.get(path)
        assert response.status_code == 200, path
        width, height = struct.unpack(">II", response.data[16:24])
        assert (width, height) == (size, size), path


def test_offline_page_is_precached(client):
    assert "/offline" in client.get("/sw.js").get_data(as_text=True)


def test_shell_uses_muscle_memory_branding_and_storage_keys(client):
    body = client.get("/offline").get_data(as_text=True)
    assert "Muscle Memory" in body
    assert "muscle-memory-theme" in body
    app_js = client.get("/static/js/app.js").get_data(as_text=True)
    workout_js = client.get("/static/js/workout.js").get_data(as_text=True)
    assert "muscle-memory-theme" in app_js
    assert "muscle-memory-rest" in workout_js
    sw = client.get("/sw.js").get_data(as_text=True)
    assert "fitness-" not in sw
