"""Login, first-run setup, logout and family account management."""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    current_app,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from ..services import accounts, csrf

auth = Blueprint("auth", __name__)


def _db_session():
    return current_app.extensions["db"].session


def _clean_next(value):
    value = str(value or "")
    if value.startswith("/") and not value.startswith("//"):
        return value
    return None


def _login_user(user):
    session.clear()
    session["user_id"] = user.id
    session.permanent = True
    csrf.rotate_token()


def _legacy_owner(db):
    return accounts.pending_owner(db)


# --------------------------------------------------------------------------- #
# first-run setup


@auth.get("/setup")
def setup():
    db = _db_session()
    if g.get("user") is not None:
        return redirect(url_for("pages.home"))
    if not accounts.setup_required(db):
        return redirect(url_for("auth.login"))
    return render_template("setup.html", legacy=_legacy_owner(db) is not None)


@auth.post("/setup")
def setup_submit():
    db = _db_session()
    if not accounts.setup_required(db):
        return redirect(url_for("auth.login"))
    owner = _legacy_owner(db)
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    confirm = request.form.get("password_confirm", "")
    if password != confirm:
        return render_template(
            "setup.html", legacy=owner is not None, username=username,
            error="Passwords do not match"), 400
    try:
        if owner is not None:
            user = accounts.claim_owner(db, owner.id, username, password)
        else:
            user = accounts.create_user(db, username, password, is_admin=True)
    except accounts.AccountError as error:
        db.rollback()
        return render_template(
            "setup.html", legacy=owner is not None, username=username,
            error=str(error)), 400
    db.commit()
    _login_user(user)
    return redirect(url_for("pages.home"))


# --------------------------------------------------------------------------- #
# login / logout


@auth.get("/login")
def login():
    if g.get("user") is not None:
        return redirect(url_for("pages.home"))
    if accounts.setup_required(_db_session()):
        return redirect(url_for("auth.setup"))
    return render_template("login.html", next=_clean_next(request.args.get("next")))


@auth.post("/login")
def login_submit():
    db = _db_session()
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    next_url = _clean_next(request.form.get("next"))
    try:
        user = accounts.authenticate(db, username, password)
    except accounts.ThrottledError as error:
        return render_template(
            "login.html", username=username, next=next_url,
            error=str(error)), 429
    if user is None:
        return render_template(
            "login.html", username=username, next=next_url,
            error="Invalid username or password"), 401
    _login_user(user)
    return redirect(next_url or url_for("pages.home"))


@auth.post("/logout")
def logout():
    session.clear()
    csrf.rotate_token()
    return redirect(url_for("auth.login", logged_out=1))


# --------------------------------------------------------------------------- #
# family accounts (admin only)


def _require_admin():
    if g.get("user") is None:
        abort(401)
    if not g.user.is_admin:
        abort(403)


def _render_users(error=None, status=200, username=""):
    users = accounts.list_users(_db_session())
    return render_template(
        "users.html", users=users, error=error, username=username), status


@auth.get("/users")
def users_index():
    _require_admin()
    return _render_users()


@auth.post("/users")
def create_member():
    _require_admin()
    db = _db_session()
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    confirm = request.form.get("password_confirm", "")
    if password != confirm:
        return _render_users(error="Passwords do not match", status=400,
                             username=username)
    try:
        accounts.create_user(
            db, username, password,
            is_admin=bool(request.form.get("is_admin")))
    except accounts.AccountError as error:
        db.rollback()
        return _render_users(error=str(error), status=400, username=username)
    db.commit()
    return redirect(url_for("auth.users_index"))


@auth.post("/users/<int:user_id>/password")
def reset_password(user_id):
    _require_admin()
    db = _db_session()
    if accounts.find_user(db, user_id) is None:
        abort(404)
    password = request.form.get("password", "")
    confirm = request.form.get("password_confirm", "")
    if password != confirm:
        return _render_users(error="Passwords do not match", status=400)
    try:
        accounts.set_password(db, user_id, password)
    except accounts.AccountError as error:
        db.rollback()
        return _render_users(error=str(error), status=400)
    db.commit()
    return redirect(url_for("auth.users_index"))


@auth.post("/users/<int:user_id>/delete")
def delete_member(user_id):
    _require_admin()
    db = _db_session()
    user = accounts.find_user(db, user_id)
    if user is None:
        abort(404)
    if user.id == g.user.id:
        return _render_users(
            error="You cannot delete your own account", status=400)
    if request.form.get("confirm") != "1":
        return _render_users(
            error="Confirm that you want to delete this account", status=400)
    accounts.delete_user(db, user_id)
    db.commit()
    return redirect(url_for("auth.users_index"))
