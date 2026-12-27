"""Family accounts: username/password rules, hashing and admin actions."""

import pytest

from app.services import accounts
from app.services.accounts import AccountError


@pytest.fixture()
def session(app):
    s = app.extensions["db"].session
    accounts.delete_user(s, app.config["TEST_USER_ID"])
    s.commit()
    yield s
    s.remove()


@pytest.fixture(autouse=True)
def _clear_throttle():
    accounts.clear_failures()
    yield
    accounts.clear_failures()


def test_create_user_normalises_username_and_hashes_password(session):
    user = accounts.create_user(session, "  Henrique ", "hunter2hunter2")
    assert user.username == "henrique"
    assert user.password_hash != "hunter2hunter2"
    assert "hunter2hunter2" not in user.password_hash
    assert user.is_admin is False
    assert not accounts.is_placeholder(user)


@pytest.mark.parametrize("bad", ["", "ab", "a" * 41, "has space", "bad/slash", "é"])
def test_invalid_usernames_are_rejected(session, bad):
    with pytest.raises(AccountError):
        accounts.create_user(session, bad, "hunter2hunter2")


@pytest.mark.parametrize("bad", ["", "short", "1234567"])
def test_short_passwords_are_rejected(session, bad):
    with pytest.raises(AccountError):
        accounts.create_user(session, "ana", bad)


def test_duplicate_usernames_are_rejected_case_insensitively(session):
    accounts.create_user(session, "Ana", "hunter2hunter2")
    with pytest.raises(AccountError):
        accounts.create_user(session, "ana", "otherpassword")


def test_authenticate_accepts_correct_credentials(session):
    user = accounts.create_user(session, "ana", "hunter2hunter2")
    assert accounts.authenticate(session, "Ana", "hunter2hunter2").id == user.id
    assert accounts.authenticate(session, "ana", "wrong-password") is None
    assert accounts.authenticate(session, "nobody", "hunter2hunter2") is None


def test_first_user_can_be_admin_and_admin_creates_members(session):
    admin = accounts.create_user(session, "admin", "hunter2hunter2", is_admin=True)
    assert admin.is_admin is True
    member = accounts.create_user(session, "kid", "kidpassword1")
    assert accounts.get_user(session, member.id).username == "kid"
    assert {u.username for u in accounts.list_users(session)} == {"admin", "kid"}


def test_set_password_changes_login_and_is_hashed(session):
    user = accounts.create_user(session, "kid", "kidpassword1")
    accounts.set_password(session, user.id, "newpassword9")
    assert accounts.authenticate(session, "kid", "kidpassword1") is None
    assert accounts.authenticate(session, "kid", "newpassword9").id == user.id
    assert user.password_hash != "newpassword9"


def test_delete_user_removes_the_account(session):
    user = accounts.create_user(session, "kid", "kidpassword1")
    accounts.delete_user(session, user.id)
    assert accounts.authenticate(session, "kid", "kidpassword1") is None
    assert accounts.count_users(session) == 0


def test_placeholder_owner_cannot_log_in_until_claimed(session):
    owner = accounts.create_legacy_owner(session)
    assert accounts.is_placeholder(owner)
    assert accounts.authenticate(session, owner.username, "") is None
    assert accounts.authenticate(session, owner.username, "anything123") is None
    assert accounts.authenticate(session, owner.username, "!") is None
    claimed = accounts.claim_owner(session, owner.id, "henrique", "hunter2hunter2")
    assert claimed.username == "henrique"
    assert not accounts.is_placeholder(claimed)
    assert accounts.authenticate(session, "henrique", "hunter2hunter2").id == owner.id


def test_claim_owner_validates_like_create(session):
    owner = accounts.create_legacy_owner(session)
    with pytest.raises(AccountError):
        accounts.claim_owner(session, owner.id, "ab", "hunter2hunter2")
    with pytest.raises(AccountError):
        accounts.claim_owner(session, owner.id, "henrique", "short")


def test_login_throttle_after_five_failures(session):
    accounts.create_user(session, "ana", "hunter2hunter2")
    for _ in range(5):
        assert accounts.authenticate(session, "ana", "wrong-password", now=100.0) is None
    assert accounts.is_throttled("ana", now=100.0)
    with pytest.raises(accounts.ThrottledError):
        accounts.authenticate(session, "ana", "hunter2hunter2", now=101.0)
    # throttle window passes
    assert not accounts.is_throttled("ana", now=100.0 + 61)
    assert accounts.authenticate(session, "ana", "hunter2hunter2", now=200.0).username == "ana"


def test_successful_login_clears_failures(session):
    accounts.create_user(session, "ana", "hunter2hunter2")
    for _ in range(4):
        accounts.authenticate(session, "ana", "wrong-password", now=100.0)
    assert accounts.authenticate(session, "ana", "hunter2hunter2", now=101.0) is not None
    for _ in range(4):
        accounts.authenticate(session, "ana", "wrong-password", now=102.0)
    assert not accounts.is_throttled("ana", now=103.0)
