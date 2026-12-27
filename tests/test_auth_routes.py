"""Login, setup, logout, login guard and the family admin page."""

import os

import pytest
from flask.testing import FlaskClient

from app import create_app
from app.services import accounts, scope, training
from conftest import (
    CsrfTestClient,
    EXERCISES_PATH,
    TEST_CSRF_TOKEN,
    login_test_client,
)
from test_migrations import _create_old_database


def _fresh_app(tmp_path, **config):
    settings = {
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % (tmp_path / "auth.db"),
        "EXERCISES_PATH": EXERCISES_PATH,
    }
    settings.update(config)
    application = create_app(settings)
    application.test_client_class = CsrfTestClient
    return application


@pytest.fixture()
def fresh(tmp_path):
    return _fresh_app(tmp_path)


def _raw(app, user_id=None):
    client = FlaskClient(app)
    with client.session_transaction() as sess:
        if user_id is not None:
            sess["user_id"] = user_id
    return client


def _with_csrf(app, user_id=None):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["csrf_token"] = TEST_CSRF_TOKEN
        if user_id is not None:
            sess["user_id"] = user_id
    return client


def _current_token(client):
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def _setup_admin(client, username="admin", password="adminpassword"):
    response = client.post("/setup", data={
        "username": username, "password": password,
        "password_confirm": password})
    assert response.status_code == 302, response.get_data(as_text=True)
    return response


def _create_member(app, username="ana", password="anapassword1", admin=False):
    with app.app_context():
        session = app.extensions["db"].session
        user = accounts.create_user(session, username, password, is_admin=admin)
        session.commit()
        user_id = user.id
        session.remove()
    return user_id


# --------------------------------------------------------------------------- #
# setup


def test_setup_creates_the_first_admin_on_a_fresh_database(fresh):
    client = _with_csrf(fresh)
    page = client.get("/setup")
    assert page.status_code == 200
    assert 'action="/setup"' in page.get_data(as_text=True)
    assert "csrf_token" in page.get_data(as_text=True)

    _setup_admin(client)
    with fresh.app_context():
        session = fresh.extensions["db"].session
        users = accounts.list_users(session)
        assert [(u.username, u.is_admin) for u in users] == [("admin", True)]
        session.remove()
    assert client.get("/").status_code in (302, 200)
    assert b"/login" not in client.get("/").headers.get("Location", "").encode()
    # setup is closed once an account exists
    assert client.get("/setup").status_code == 302
    second = _with_csrf(fresh)
    blocked = second.post("/setup", data={
        "username": "other", "password": "otherpassword",
        "password_confirm": "otherpassword"})
    assert blocked.status_code == 302
    with fresh.app_context():
        session = fresh.extensions["db"].session
        assert accounts.count_users(session) == 1
        session.remove()


def test_setup_validation_errors_render_400_without_creating_user(fresh):
    client = _with_csrf(fresh)
    mismatch = client.post("/setup", data={
        "username": "admin", "password": "adminpassword",
        "password_confirm": "different123"})
    assert mismatch.status_code == 400
    short = client.post("/setup", data={
        "username": "admin", "password": "short", "password_confirm": "short"})
    assert short.status_code == 400
    bad_name = client.post("/setup", data={
        "username": "a b", "password": "adminpassword",
        "password_confirm": "adminpassword"})
    assert bad_name.status_code == 400
    with fresh.app_context():
        assert accounts.count_users(fresh.extensions["db"].session) == 0
        fresh.extensions["db"].session.remove()


def test_setup_claims_existing_data_owner(tmp_path):
    db_path = tmp_path / "legacy.db"
    _create_old_database(str(db_path))
    app = create_app({
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % db_path,
        "EXERCISES_PATH": EXERCISES_PATH,
    })
    app.test_client_class = CsrfTestClient
    client = _with_csrf(app)
    page = client.get("/setup").get_data(as_text=True)
    assert "existing data" in page.lower()
    owner_id = None
    with app.app_context():
        owner_id = accounts.get_user_by_username(
            app.extensions["db"].session, "owner").id
        app.extensions["db"].session.remove()

    _setup_admin(client, username="henrique", password="hunter2hunter2")
    with app.app_context():
        session = app.extensions["db"].session
        users = accounts.list_users(session)
        assert [u.username for u in users] == ["henrique"]
        assert users[0].id == owner_id
        scope.bind_user(session, owner_id)
        assert training.get_plan(session, 1).name == "Old Plan"
        session.remove()
    assert client.get("/").status_code == 200


# --------------------------------------------------------------------------- #
# login / logout


def test_login_flow_and_wrong_credentials(fresh):
    admin = _with_csrf(fresh)
    _setup_admin(admin)
    accounts.clear_failures()

    anon = _with_csrf(fresh)
    page = anon.get("/login")
    assert page.status_code == 200
    assert 'action="/login"' in page.get_data(as_text=True)

    bad = anon.post("/login", data={"username": "admin", "password": "wrong-password"})
    assert bad.status_code == 401
    assert "invalid username or password" in bad.get_data(as_text=True).lower()

    ok = anon.post("/login", data={"username": "Admin", "password": "adminpassword"})
    assert ok.status_code == 302
    assert ok.headers["Location"].endswith("/")
    home = anon.get("/")
    assert home.status_code == 302
    assert home.headers["Location"].endswith("/welcome")
    anon.post("/welcome", data={"skip": "1"}, headers={"X-CSRF-Token": _current_token(anon)})
    assert anon.get("/").status_code == 200


def test_login_honours_only_local_next_urls(fresh):
    _create_member(fresh, "ana", "anapassword1")
    client = _with_csrf(fresh)
    local = client.post("/login", data={
        "username": "ana", "password": "anapassword1", "next": "/plans"})
    assert local.status_code == 302
    assert local.headers["Location"].endswith("/plans")

    anon = _with_csrf(fresh)
    external = anon.post("/login", data={
        "username": "ana", "password": "anapassword1",
        "next": "https://evil.example/phish"})
    assert external.status_code == 302
    assert external.headers["Location"].endswith("/")
    protocol_relative = _with_csrf(fresh).post("/login", data={
        "username": "ana", "password": "anapassword1", "next": "//evil.example"})
    assert protocol_relative.headers["Location"].endswith("/")


def test_login_is_throttled_after_five_failures(fresh):
    _create_member(fresh, "ana", "anapassword1")
    accounts.clear_failures()
    client = _with_csrf(fresh)
    for _ in range(5):
        bad = client.post("/login", data={"username": "ana", "password": "wrong-pass"})
        assert bad.status_code == 401
    throttled = client.post("/login", data={
        "username": "ana", "password": "anapassword1"})
    assert throttled.status_code == 429
    assert "too many" in throttled.get_data(as_text=True).lower()
    accounts.clear_failures()


def test_login_when_no_users_redirects_to_setup(fresh):
    client = _with_csrf(fresh)
    response = client.get("/login")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/setup")


def test_login_rotates_csrf_token(fresh):
    _create_member(fresh, "ana", "anapassword1")
    client = _with_csrf(fresh)
    with client.session_transaction() as sess:
        before = sess["csrf_token"]
    client.post("/login", data={"username": "ana", "password": "anapassword1"})
    client.get("/")
    with client.session_transaction() as sess:
        after = sess["csrf_token"]
        assert sess["user_id"]
    assert after != before


def test_logout_clears_the_session_and_rotates_csrf(fresh):
    _create_member(fresh, "ana", "anapassword1")
    client = _with_csrf(fresh)
    client.post("/login", data={"username": "ana", "password": "anapassword1"})
    client.get("/")
    token = _current_token(client)
    out = client.post("/logout", headers={"X-CSRF-Token": token})
    assert out.status_code == 302
    assert "/login" in out.headers["Location"]
    with client.session_transaction() as sess:
        assert "user_id" not in sess
        assert sess["csrf_token"] != token
    assert client.get("/").status_code == 302
    landing = client.get(out.headers["Location"]).get_data(as_text=True)
    assert 'data-clear-caches="1"' in landing


def test_session_cookie_flags_and_lifetime(fresh):
    assert fresh.config["SESSION_COOKIE_HTTPONLY"] is True
    assert fresh.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert fresh.config["PERMANENT_SESSION_LIFETIME"].days == 30
    _create_member(fresh, "ana", "anapassword1")
    client = _with_csrf(fresh)
    response = client.post("/login", data={"username": "ana", "password": "anapassword1"})
    cookie = response.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie


def test_secure_cookie_flag_is_configurable(tmp_path):
    app = _fresh_app(tmp_path, SESSION_COOKIE_SECURE=True)
    _create_member(app, "ana", "anapassword1")
    client = _with_csrf(app)
    response = client.post("/login", data={"username": "ana", "password": "anapassword1"})
    assert "Secure" in response.headers.get("Set-Cookie", "")


# --------------------------------------------------------------------------- #
# guard


def test_guard_redirects_pages_and_401s_the_api(app):
    client = FlaskClient(app)
    for path in ("/", "/plans", "/workouts", "/progress", "/settings", "/programs"):
        response = client.get(path)
        assert response.status_code == 302, path
        assert "/login?next=" in response.headers["Location"], path
    api = client.get("/api/plans")
    assert api.status_code == 401
    assert api.get_json() == {"error": "login required"}
    assert client.post("/api/plans", json={"name": "X"}).status_code in (401, 403)
    assert client.get("/users").status_code == 302


def test_public_paths_stay_open(app):
    client = FlaskClient(app)
    for path in ("/healthz", "/sw.js", "/manifest.webmanifest", "/offline",
                 "/static/css/app.css", "/login", "/login?next=/plans"):
        assert client.get(path).status_code == 200, path


# --------------------------------------------------------------------------- #
# family admin page


def test_admin_creates_resets_and_deletes_members(app, client):
    page = client.get("/users")
    assert page.status_code == 200
    assert 'action="/users"' in page.get_data(as_text=True)

    created = client.post("/users", data={
        "username": "kid", "password": "kidpassword1",
        "password_confirm": "kidpassword1"})
    assert created.status_code == 302
    with app.app_context():
        session = app.extensions["db"].session
        kid = accounts.get_user_by_username(session, "kid")
        assert kid is not None and kid.is_admin is False
        kid_id = kid.id
        session.remove()
    body = client.get("/users").get_data(as_text=True)
    assert "kid" in body

    # member owns data that must disappear with the account
    with app.app_context():
        session = app.extensions["db"].session
        scope.bind_user(session, kid_id)
        training.create_plan(session, "Kid plan")
        session.commit()
        session.remove()

    reset = client.post("/users/%d/password" % kid_id, data={
        "password": "newkidpass1", "password_confirm": "newkidpass1"})
    assert reset.status_code == 302
    with app.app_context():
        session = app.extensions["db"].session
        assert accounts.authenticate(session, "kid", "kidpassword1") is None
        assert accounts.authenticate(session, "kid", "newkidpass1") is not None
        session.remove()
    accounts.clear_failures()

    bad = client.post("/users", data={
        "username": "kid", "password": "kidpassword1",
        "password_confirm": "kidpassword1"})
    assert bad.status_code == 400

    deleted = client.post("/users/%d/delete" % kid_id, data={"confirm": "1"})
    assert deleted.status_code == 302
    with app.app_context():
        session = app.extensions["db"].session
        assert accounts.get_user_by_username(session, "kid") is None
        from app.models import Plan

        assert session.query(Plan).count() == 0
        session.remove()


def test_admin_cannot_delete_their_own_account(app, client):
    response = client.post("/users/%d/delete" % app.config["TEST_USER_ID"],
                           data={"confirm": "1"})
    assert response.status_code == 400
    with app.app_context():
        assert accounts.count_users(app.extensions["db"].session) == 1
        app.extensions["db"].session.remove()


def test_deleting_a_member_requires_confirmation(app, client):
    member_id = _create_member(app, "ana", "anapassword1")
    response = client.post("/users/%d/delete" % member_id)
    assert response.status_code == 400
    with app.app_context():
        assert accounts.count_users(app.extensions["db"].session) == 2
        app.extensions["db"].session.remove()


def test_members_cannot_open_the_users_page(app):
    member_id = _create_member(app, "ana", "anapassword1")
    member = login_test_client(app, member_id)
    assert member.get("/users").status_code == 403
    assert member.post("/users", data={
        "username": "eve", "password": "evepassword1",
        "password_confirm": "evepassword1"}).status_code == 403
    assert member.post("/users/%d/password" % app.config["TEST_USER_ID"], data={
        "password": "hacked12345",
        "password_confirm": "hacked12345"}).status_code == 403
    assert member.post("/users/%d/delete" % app.config["TEST_USER_ID"],
                       data={"confirm": "1"}).status_code == 403


def test_password_reset_requires_matching_confirmation(app, client):
    member_id = _create_member(app, "ana", "anapassword1")
    response = client.post("/users/%d/password" % member_id, data={
        "password": "newpassword9", "password_confirm": "different123"})
    assert response.status_code == 400
    with app.app_context():
        session = app.extensions["db"].session
        assert accounts.authenticate(session, "ana", "anapassword1") is not None
        session.remove()
    accounts.clear_failures()


def test_unknown_user_operations_are_404(app, client):
    assert client.post("/users/999/password", data={
        "password": "newpassword9",
        "password_confirm": "newpassword9"}).status_code == 404
    assert client.post("/users/999/delete", data={"confirm": "1"}).status_code == 404


# --------------------------------------------------------------------------- #
# configuration


def test_secret_key_must_be_set_outside_testing(tmp_path):
    with pytest.raises(RuntimeError):
        create_app({
            "DATABASE_URL": "sqlite:///%s" % (tmp_path / "x.db"),
            "EXERCISES_PATH": EXERCISES_PATH,
            "SECRET_KEY": "dev-only-change-me",
        })
    ok = create_app({
        "DATABASE_URL": "sqlite:///%s" % (tmp_path / "y.db"),
        "EXERCISES_PATH": EXERCISES_PATH,
        "SECRET_KEY": "a-real-secret",
    })
    assert ok.config["SECRET_KEY"] == "a-real-secret"


def test_logout_clears_the_offline_cache_script(client):
    script = client.get("/static/js/app.js").get_data(as_text=True)
    assert "caches.keys" in script and "caches.delete" in script
