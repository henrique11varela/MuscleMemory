"""Family accounts: username/password authentication and admin actions."""

from __future__ import annotations

import re
import time

from werkzeug.security import check_password_hash, generate_password_hash

from sqlalchemy import delete as sa_delete

from ..models import (
    CustomExercise,
    ExerciseFavorite,
    Measurement,
    Plan,
    Program,
    Setting,
    User,
    Workout,
)
from . import scope

USERNAME_RE = re.compile(r"^[a-z0-9._-]{3,40}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 200

MAX_FAILURES = 5
WINDOW_SECONDS = 60

# placeholder hash that can never match a password (legacy data owner)
PLACEHOLDER_HASH = "!unusable"

# In-process login throttle: username -> [failure timestamps]
_FAILURES: dict[str, list[float]] = {}


class AccountError(ValueError):
    """Invalid account input or admin action."""


class ThrottledError(AccountError):
    """Too many failed login attempts for this username."""


# --------------------------------------------------------------------------- #
# validation helpers


def normalize_username(username):
    return str(username or "").strip().lower()


def validate_username(username):
    clean = normalize_username(username)
    if not clean:
        raise AccountError("username is required")
    if not USERNAME_RE.match(clean):
        raise AccountError(
            "username must be 3-40 characters: letters, numbers, dot, dash or underscore")
    return clean


def validate_password(password):
    value = "" if password is None else str(password)
    if len(value) < MIN_PASSWORD_LENGTH:
        raise AccountError(
            "password must be at least %d characters" % MIN_PASSWORD_LENGTH)
    if len(value) > MAX_PASSWORD_LENGTH:
        raise AccountError("password is too long")
    return value


# --------------------------------------------------------------------------- #
# login throttle (in-process, per username)


def clear_failures(username=None):
    if username is None:
        _FAILURES.clear()
        return
    _FAILURES.pop(normalize_username(username), None)


def _recent_failures(username, now):
    cutoff = now - WINDOW_SECONDS
    return [stamp for stamp in _FAILURES.get(username, []) if stamp > cutoff]


def is_throttled(username, now=None):
    now = time.monotonic() if now is None else now
    key = normalize_username(username)
    return len(_recent_failures(key, now)) >= MAX_FAILURES


def record_failure(username, now=None):
    now = time.monotonic() if now is None else now
    key = normalize_username(username)
    failures = _recent_failures(key, now)
    failures.append(now)
    _FAILURES[key] = failures


# --------------------------------------------------------------------------- #
# users


def count_users(session):
    return session.query(User).count()


def pending_owner(session):
    """Placeholder owner left by the v3 migration, if still unclaimed."""
    owner = get_user_by_username(session, "owner")
    if owner is not None and is_placeholder(owner):
        return owner
    return None


def setup_required(session):
    """True while the app has no usable account (fresh or unclaimed data)."""
    return count_users(session) == 0 or pending_owner(session) is not None


def list_users(session):
    return session.query(User).order_by(User.username.asc()).all()


def get_user(session, user_id):
    user = session.get(User, user_id)
    if user is None:
        raise AccountError("user not found")
    return user


def find_user(session, user_id):
    try:
        return session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


def get_user_by_username(session, username):
    key = normalize_username(username)
    if not key:
        return None
    return session.query(User).filter(User.username == key).first()


def create_user(session, username, password, is_admin=False):
    clean_username = validate_username(username)
    clean_password = validate_password(password)
    if get_user_by_username(session, clean_username) is not None:
        raise AccountError("username already exists")
    user = User(
        username=clean_username,
        password_hash=generate_password_hash(clean_password),
        is_admin=bool(is_admin),
    )
    session.add(user)
    session.flush()
    return user


def set_password(session, user_id, password):
    clean_password = validate_password(password)
    user = get_user(session, user_id)
    user.password_hash = generate_password_hash(clean_password)
    session.flush()
    return user


def delete_user(session, user_id):
    """Delete an account and every row it owns (children cascade via FK)."""
    user = get_user(session, user_id)
    with scope.system_access(session):
        for model in (Setting, Measurement, ExerciseFavorite, CustomExercise,
                      Program, Workout, Plan):
            session.execute(sa_delete(model).where(model.user_id == user_id))
        session.delete(user)
        session.flush()


def is_placeholder(user):
    return bool(user) and user.password_hash == PLACEHOLDER_HASH


def create_legacy_owner(session):
    """Placeholder owner for data that predates multiuser accounts."""
    owner = User(
        username="owner",
        password_hash=PLACEHOLDER_HASH,
        is_admin=True,
    )
    session.add(owner)
    session.flush()
    return owner


def claim_owner(session, user_id, username, password):
    """Give the placeholder owner a real username and password."""
    clean_username = validate_username(username)
    clean_password = validate_password(password)
    user = get_user(session, user_id)
    existing = get_user_by_username(session, clean_username)
    if existing is not None and existing.id != user.id:
        raise AccountError("username already exists")
    user.username = clean_username
    user.password_hash = generate_password_hash(clean_password)
    user.is_admin = True
    session.flush()
    return user


def authenticate(session, username, password, now=None):
    """Return the User for valid credentials, None otherwise."""
    now = time.monotonic() if now is None else now
    key = normalize_username(username)
    if is_throttled(key, now=now):
        raise ThrottledError("too many attempts, wait a minute and try again")
    user = get_user_by_username(session, key)
    valid = False
    if user is not None and not is_placeholder(user):
        try:
            valid = check_password_hash(user.password_hash, str(password or ""))
        except (ValueError, TypeError):
            valid = False
    if not valid:
        record_failure(key, now=now)
        return None
    clear_failures(key)
    return user
