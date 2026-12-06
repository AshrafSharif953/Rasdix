"""Local accounts: hashing, sign-in, and what each role is allowed to do."""
import json

import pytest

from waznoun import accounts


@pytest.fixture
def store(tmp_path):
    return tmp_path / "users.json"


def test_a_fresh_install_has_no_users_and_no_login(store):
    assert accounts.has_users(store) is False
    assert accounts.can(None, "upload") is True          # nothing configured yet: works like before


def test_password_is_never_stored_in_clear(store):
    accounts.create_user("Ashraf", "correct horse battery", "admin", store)
    raw = store.read_text(encoding="utf-8")
    assert "correct horse battery" not in raw
    rec = json.loads(raw)["Ashraf"]
    assert rec["salt"] and rec["digest"] and rec["iterations"] >= 100_000


def test_sign_in_accepts_the_right_password_and_refuses_the_wrong_one(store):
    accounts.create_user("Ashraf", "correct horse battery", "admin", store)
    assert accounts.check_password("Ashraf", "correct horse battery", store).role == "admin"
    assert accounts.check_password("Ashraf", "wrong password", store) is None
    assert accounts.check_password("nobody", "correct horse battery", store) is None


def test_short_passwords_and_unknown_roles_are_refused(store):
    with pytest.raises(ValueError):
        accounts.create_user("A", "short", "admin", store)
    with pytest.raises(ValueError):
        accounts.create_user("A", "long enough password", "owner", store)
    with pytest.raises(ValueError):
        accounts.create_user("", "long enough password", "admin", store)


def test_roles_decide_what_is_allowed(store):
    assert accounts.can("admin", "users") and accounts.can("admin", "export")
    assert accounts.can("analyst", "upload") and accounts.can("analyst", "export")
    assert accounts.can("analyst", "users") is False
    assert accounts.can("viewer", "report") is True
    assert accounts.can("viewer", "upload") is False and accounts.can("viewer", "export") is False


def test_role_change_and_password_change(store):
    accounts.create_user("Sara", "a long password", "viewer", store)
    assert accounts.set_role("Sara", "analyst", store) is True
    assert accounts.check_password("Sara", "a long password", store).role == "analyst"
    assert accounts.change_password("Sara", "another password", store) is True
    assert accounts.check_password("Sara", "another password", store) is not None
    assert accounts.check_password("Sara", "a long password", store) is None


def test_the_last_admin_cannot_be_deleted(store):
    accounts.create_user("Ashraf", "a long password", "admin", store)
    accounts.create_user("Sara", "a long password", "analyst", store)
    assert accounts.delete_user("Sara", store) is True
    with pytest.raises(ValueError):
        accounts.delete_user("Ashraf", store)
    assert [u["name"] for u in accounts.users(store)] == ["Ashraf"]
