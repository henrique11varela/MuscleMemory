"""Session-bound CSRF tokens for every unsafe request."""

from __future__ import annotations

import hmac
import secrets

from flask import request, session
from markupsafe import Markup, escape

TOKEN_KEY = "csrf_token"
HEADER_NAME = "X-CSRF-Token"
FIELD_NAME = "csrf_token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})


def get_token():
    """Return the session's CSRF token, creating one on first use."""
    token = session.get(TOKEN_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[TOKEN_KEY] = token
    return token


def rotate_token():
    """Replace the token (call on login and logout)."""
    token = secrets.token_urlsafe(32)
    session[TOKEN_KEY] = token
    return token


def input_field():
    """Hidden form field with the current token."""
    return Markup(
        '<input type="hidden" name="%s" value="%s">'
        % (FIELD_NAME, escape(get_token())))


def provided_token():
    header = request.headers.get(HEADER_NAME)
    if header:
        return header.strip()
    return (request.form.get(FIELD_NAME) or "").strip()


def is_safe_method(method):
    return str(method or "").upper() in SAFE_METHODS


def validate():
    expected = session.get(TOKEN_KEY)
    provided = provided_token()
    if not expected or not provided:
        return False
    return hmac.compare_digest(str(expected), str(provided))
