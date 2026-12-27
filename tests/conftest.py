"""Shared pytest fixtures. Written before the app exists."""

import os
import sys

import pytest
from sqlalchemy.orm import scoped_session, sessionmaker

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask.testing import FlaskClient  # noqa: E402

from app import create_app  # noqa: E402
from app.services import accounts, scope  # noqa: E402

TEST_CSRF_TOKEN = "test-csrf-token"


class CsrfTestClient(FlaskClient):
    """Test client that attaches the CSRF token header to unsafe requests."""

    def open(self, *args, **kwargs):
        method = kwargs.get("method")
        if method is None and len(args) > 1 and isinstance(args[1], str):
            method = args[1]
        method = (method or "GET").upper()
        if method not in ("GET", "HEAD", "OPTIONS", "TRACE"):
            headers = dict(kwargs.get("headers") or {})
            headers.setdefault("X-CSRF-Token", TEST_CSRF_TOKEN)
            kwargs["headers"] = headers
        return super().open(*args, **kwargs)

EXERCISES_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data", "exercises.json")


def setup_test_app(application, username="tester"):
    """Create a default admin account and bind new sessions to it."""
    registry = application.extensions["db"]
    session = registry.session
    user = accounts.create_user(session, username, "tester-password", is_admin=True)
    session.commit()
    user_id = user.id
    session.remove()

    factory = sessionmaker(bind=registry.engine, expire_on_commit=False, future=True,
                           info={scope.SCOPE_KEY: user_id})
    registry.session = scoped_session(factory)
    application.config["TEST_USER_ID"] = user_id
    application.test_client_class = CsrfTestClient
    return user_id


def login_test_client(application, user_id):
    client = application.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["csrf_token"] = TEST_CSRF_TOKEN
    return client


@pytest.fixture()
def app(tmp_path):
    database = tmp_path / "test.db"
    application = create_app({
        "TESTING": True,
        "DATABASE_URL": "sqlite:///%s" % database,
        "EXERCISES_PATH": EXERCISES_PATH,
    })
    setup_test_app(application)
    yield application
    application.extensions["db"].session.remove()


@pytest.fixture()
def client(app):
    return login_test_client(app, app.config["TEST_USER_ID"])


def csrf_client(application):
    """Anonymous client whose unsafe requests carry a matching CSRF token."""
    application.test_client_class = CsrfTestClient
    client = application.test_client()
    with client.session_transaction() as sess:
        sess["csrf_token"] = TEST_CSRF_TOKEN
    return client
