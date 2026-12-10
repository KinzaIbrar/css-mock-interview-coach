import pytest

from app.core.security import hash_password
from app.models.user import User
from tests.conftest import PASSWORD, auth, register

COMMON_PASSWORD = "123456"  # near the top of SecLists' 10k-most-common list


@pytest.mark.parametrize(
    "password",
    [
        "short9pw",  # 8 chars, below the 10-char minimum
        COMMON_PASSWORD,
    ],
)
def test_register_rejects_weak_new_passwords(client, password):
    r = client.post(
        "/api/auth/register",
        json={"email": "weak@example.com", "password": password, "full_name": "X"},
    )
    assert r.status_code == 422


def test_register_accepts_a_strong_new_password(client):
    r = client.post(
        "/api/auth/register",
        json={"email": "strong@example.com", "password": "a-strong-passphrase", "full_name": "X"},
    )
    assert r.status_code == 201


@pytest.mark.parametrize("password", ["short9pw", COMMON_PASSWORD])
def test_change_password_rejects_weak_new_passwords(client, password):
    token = register(client, "a@example.com")
    r = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": password},
        headers=auth(token),
    )
    assert r.status_code == 422


@pytest.mark.parametrize("password", ["short9pw", COMMON_PASSWORD])
def test_reset_password_rejects_weak_new_passwords(client, password):
    register(client, "a@example.com")
    reset_token = client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).json()["dev_reset_token"]
    r = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": password})
    assert r.status_code == 422


def test_login_accepts_a_legacy_user_with_a_short_password(client, db_session):
    """The password policy (min 10 chars, blocklist) applies only to passwords being newly SET
    (register/change-password/reset-password); a pre-existing account created before this policy
    existed must keep logging in with whatever password it already has."""
    with db_session() as db:
        db.add(
            User(
                email="legacy@example.com",
                full_name="Legacy User",
                hashed_password=hash_password("short"),
                preferences={},
            )
        )
        db.commit()

    r = client.post("/api/auth/login", json={"email": "legacy@example.com", "password": "short"})
    assert r.status_code == 200
