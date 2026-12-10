from app.core.security import create_access_token
from tests.conftest import PASSWORD, auth, register

NEW_PASSWORD = "brand-new-passphrase"


def test_logout_revokes_the_current_token(client):
    token = register(client, "a@example.com")
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 200
    r = client.post("/api/auth/logout", headers=auth(token))
    assert r.status_code == 204
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 401


def test_logout_requires_auth(client):
    assert client.post("/api/auth/logout").status_code == 401


def test_logout_does_not_affect_other_users(client, user_a, user_b):
    client.post("/api/auth/logout", headers=user_a)
    assert client.get("/api/auth/me", headers=user_b).status_code == 200


def test_change_password_revokes_old_token_and_issues_a_working_one(client):
    token = register(client, "a@example.com")
    r = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=auth(token),
    )
    assert r.status_code == 200
    new_token = r.json()["access_token"]

    assert client.get("/api/auth/me", headers=auth(token)).status_code == 401
    assert client.get("/api/auth/me", headers=auth(new_token)).status_code == 200


def test_change_password_requires_correct_current_password(client):
    token = register(client, "a@example.com")
    r = client.post(
        "/api/auth/change-password",
        json={"current_password": "wrong-password", "new_password": NEW_PASSWORD},
        headers=auth(token),
    )
    assert r.status_code == 401
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 200


def test_change_password_lets_user_log_in_with_the_new_password(client):
    token = register(client, "a@example.com")
    client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=auth(token),
    )
    r = client.post("/api/auth/login", json={"email": "a@example.com", "password": NEW_PASSWORD})
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 401


def test_token_with_mismatched_version_is_rejected(client):
    register(client, "a@example.com")
    stale = create_access_token(1, token_version=99)
    assert client.get("/api/auth/me", headers=auth(stale)).status_code == 401
