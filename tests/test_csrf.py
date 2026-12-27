"""CSRF protection on every unsafe request (forms and JSON API)."""

import os
import re

import pytest
from flask.testing import FlaskClient

TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "templates")


@pytest.fixture()
def raw_client(app):
    client = FlaskClient(app)
    with client.session_transaction() as sess:
        sess["user_id"] = app.config["TEST_USER_ID"]
    return client


def session_token(client, path="/welcome"):
    response = client.get(path)
    assert response.status_code in (200, 302)
    with client.session_transaction() as sess:
        token = sess.get("csrf_token")
    assert token
    return token


def test_page_post_without_token_is_rejected(app, raw_client):
    response = raw_client.post("/plans", data={"name": "Sneaky"})
    assert response.status_code == 400
    assert "csrf" in response.get_data(as_text=True).lower()
    assert raw_client.get("/api/plans").get_json()["plans"] == []


def test_page_post_with_form_token_succeeds(raw_client):
    token = session_token(raw_client)
    response = raw_client.post("/plans", data={"name": "Legit", "csrf_token": token})
    assert response.status_code == 302
    names = [plan["name"] for plan in raw_client.get("/api/plans").get_json()["plans"]]
    assert names == ["Legit"]


def test_page_post_with_wrong_token_is_rejected(app, raw_client):
    session_token(raw_client)
    response = raw_client.post("/plans", data={"name": "Nope", "csrf_token": "wrong"})
    assert response.status_code == 400
    assert raw_client.get("/api/plans").get_json()["plans"] == []


@pytest.mark.parametrize("method,path", [
    ("post", "/api/plans"),
    ("patch", "/api/plans/1"),
    ("delete", "/api/plans/1"),
    ("post", "/api/workouts"),
])
def test_api_unsafe_without_token_returns_403_json(raw_client, method, path):
    response = getattr(raw_client, method)(path, json={"name": "X"})
    assert response.status_code == 403
    assert response.get_json() == {"error": "invalid csrf token"}


def test_api_unsafe_with_header_succeeds(raw_client):
    token = session_token(raw_client)
    response = raw_client.post(
        "/api/plans", json={"name": "Legit"},
        headers={"X-CSRF-Token": token})
    assert response.status_code == 201
    assert response.get_json()["name"] == "Legit"


def test_api_unsafe_with_wrong_header_is_rejected(raw_client):
    session_token(raw_client)
    response = raw_client.post(
        "/api/plans", json={"name": "Nope"}, headers={"X-CSRF-Token": "nope"})
    assert response.status_code == 403


def test_safe_methods_need_no_token(raw_client):
    assert raw_client.get("/api/plans").status_code == 200
    assert raw_client.get("/welcome").status_code == 200
    assert raw_client.options("/plans").status_code in (200, 405)


def test_healthz_is_exempt(raw_client):
    response = raw_client.post("/healthz")
    assert response.status_code != 403


def test_pages_expose_csrf_meta_and_fetch_wrapper_sends_header(client):
    body = client.get("/welcome").get_data(as_text=True)
    assert '<meta name="csrf-token"' in body
    script = client.get("/static/js/app.js").get_data(as_text=True)
    assert "X-CSRF-Token" in script


def test_every_mutating_form_has_a_csrf_token():
    missing = []
    for name in sorted(os.listdir(TEMPLATES_DIR)):
        if not name.endswith(".html"):
            continue
        text = open(os.path.join(TEMPLATES_DIR, name)).read()
        for match in re.finditer(r"<form\b[^>]*>.*?</form>", text, re.S):
            block = match.group(0)
            opening = re.match(r"<form\b[^>]*>", block).group(0)
            method = re.search(r'method\s*=\s*"([^"]+)"', opening)
            method = (method.group(1) if method else "get").lower()
            if method == "get":
                continue
            if "csrf_input" not in block and "csrf_token" not in block:
                line = text[:match.start()].count("\n") + 1
                missing.append("%s:%d" % (name, line))
    assert missing == []


def test_js_set_autosave_sends_csrf_header(client):
    script = client.get("/static/js/workout.js").get_data(as_text=True)
    assert "X-CSRF-Token" in script or "csrf" in script.lower()
