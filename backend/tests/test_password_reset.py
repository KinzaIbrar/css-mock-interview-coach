from app.core.config import settings
from tests.conftest import PASSWORD, auth, register

NEW_PASSWORD = "brand-new-passphrase"


def test_forgot_password_returns_dev_token_for_known_email(client):
    register(client, "a@example.com")
    r = client.post("/api/auth/forgot-password", json={"email": "A@Example.com"})
    assert r.status_code == 200
    assert r.json()["dev_reset_token"]


def test_forgot_password_does_not_reveal_whether_the_email_exists(client):
    register(client, "a@example.com")
    known = client.post("/api/auth/forgot-password", json={"email": "a@example.com"})
    unknown = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json()["message"] == unknown.json()["message"]
    assert unknown.json()["dev_reset_token"] is None


def test_reset_password_with_valid_token_changes_password(client):
    register(client, "a@example.com")
    token = client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).json()["dev_reset_token"]
    r = client.post("/api/auth/reset-password", json={"token": token, "new_password": NEW_PASSWORD})
    assert r.status_code == 200

    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": NEW_PASSWORD}).status_code == 200


def test_reset_password_revokes_existing_tokens(client):
    old_token = register(client, "a@example.com")
    reset_token = client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).json()["dev_reset_token"]
    client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": NEW_PASSWORD})
    assert client.get("/api/auth/me", headers=auth(old_token)).status_code == 401


def test_reset_token_is_single_use(client):
    register(client, "a@example.com")
    reset_token = client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).json()["dev_reset_token"]
    first = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": NEW_PASSWORD})
    assert first.status_code == 200
    second = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": "another-new-pass"})
    assert second.status_code == 400


def test_reset_password_rejects_unknown_or_garbage_token(client):
    register(client, "a@example.com")
    r = client.post("/api/auth/reset-password", json={"token": "not-a-real-token", "new_password": NEW_PASSWORD})
    assert r.status_code == 400


def test_reset_password_rejects_expired_token(client, monkeypatch):
    monkeypatch.setattr(settings, "password_reset_token_expire_minutes", -1)
    register(client, "a@example.com")
    reset_token = client.post("/api/auth/forgot-password", json={"email": "a@example.com"}).json()["dev_reset_token"]
    r = client.post("/api/auth/reset-password", json={"token": reset_token, "new_password": NEW_PASSWORD})
    assert r.status_code == 400
