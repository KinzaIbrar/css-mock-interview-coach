from tests.conftest import PASSWORD, auth, register


def test_update_me_changes_full_name(client):
    token = register(client, "a@example.com", "Old Name")
    r = client.patch("/api/auth/me", json={"full_name": "New Name"}, headers=auth(token))
    assert r.status_code == 200
    assert r.json()["full_name"] == "New Name"
    assert client.get("/api/auth/me", headers=auth(token)).json()["full_name"] == "New Name"


def test_update_me_merges_preferences_shallowly(client):
    token = register(client, "a@example.com")
    client.patch("/api/auth/me", json={"preferences": {"theme": "dark", "voice": "on"}}, headers=auth(token))
    r = client.patch("/api/auth/me", json={"preferences": {"theme": "light"}}, headers=auth(token))
    assert r.json()["preferences"] == {"theme": "light", "voice": "on"}


def test_update_me_omitted_fields_are_unchanged(client):
    token = register(client, "a@example.com", "Keep Me")
    r = client.patch("/api/auth/me", json={}, headers=auth(token))
    assert r.status_code == 200
    assert r.json()["full_name"] == "Keep Me"


def test_update_me_rejects_blank_name(client):
    token = register(client, "a@example.com")
    r = client.patch("/api/auth/me", json={"full_name": "   "}, headers=auth(token))
    assert r.status_code == 422


def test_update_me_isolated_between_users(client, user_a, user_b):
    client.patch("/api/auth/me", json={"full_name": "A's New Name"}, headers=user_a)
    b = client.get("/api/auth/me", headers=user_b).json()
    assert b["full_name"] == "User B"


def test_consent_defaults_to_not_granted(client):
    token = register(client, "a@example.com")
    r = client.get("/api/auth/me/consent", headers=auth(token))
    assert r.status_code == 200
    body = r.json()
    for key in ("camera", "microphone", "research"):
        assert body[key] == {"granted": False, "updated_at": None}


def test_consent_update_sets_flag_and_timestamp(client):
    token = register(client, "a@example.com")
    r = client.put("/api/auth/me/consent", json={"camera": True}, headers=auth(token))
    assert r.status_code == 200
    body = r.json()
    assert body["camera"]["granted"] is True
    assert body["camera"]["updated_at"] is not None
    assert body["microphone"] == {"granted": False, "updated_at": None}


def test_consent_update_is_partial(client):
    token = register(client, "a@example.com")
    client.put("/api/auth/me/consent", json={"camera": True, "microphone": True}, headers=auth(token))
    r = client.put("/api/auth/me/consent", json={"camera": False}, headers=auth(token))
    body = r.json()
    assert body["camera"]["granted"] is False
    assert body["microphone"]["granted"] is True


def test_consent_isolated_between_users(client, user_a, user_b):
    client.put("/api/auth/me/consent", json={"camera": True}, headers=user_a)
    b = client.get("/api/auth/me/consent", headers=user_b).json()
    assert b["camera"] == {"granted": False, "updated_at": None}


def test_delete_account_requires_correct_password(client):
    token = register(client, "a@example.com")
    r = client.request("DELETE", "/api/auth/me", json={"password": "wrong-password"}, headers=auth(token))
    assert r.status_code == 401
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 200


def test_delete_account_removes_the_account(client):
    token = register(client, "a@example.com")
    r = client.request("DELETE", "/api/auth/me", json={"password": PASSWORD}, headers=auth(token))
    assert r.status_code == 204
    assert client.get("/api/auth/me", headers=auth(token)).status_code == 401
    login = client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD})
    assert login.status_code == 401


def test_delete_account_does_not_affect_other_users(client, user_a, user_b):
    r = client.request("DELETE", "/api/auth/me", json={"password": PASSWORD}, headers=user_a)
    assert r.status_code == 204
    assert client.get("/api/auth/me", headers=user_b).status_code == 200


def test_account_endpoints_require_auth(client):
    assert client.patch("/api/auth/me", json={}).status_code == 401
    assert client.get("/api/auth/me/consent").status_code == 401
    assert client.put("/api/auth/me/consent", json={}).status_code == 401
    assert client.request("DELETE", "/api/auth/me", json={"password": "x"}).status_code == 401
