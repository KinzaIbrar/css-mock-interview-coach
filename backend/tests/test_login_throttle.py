from app.core.config import settings
from tests.conftest import PASSWORD, register

WRONG = {"password": "wrong-password-value"}


def test_email_locks_out_after_max_failures(client):
    register(client, "a@example.com")
    for _ in range(settings.login_throttle_email_max_failures):
        r = client.post("/api/auth/login", json={"email": "a@example.com", **WRONG})
        assert r.status_code == 401
    locked = client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD})
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers


def test_lockout_is_scoped_to_the_email_not_other_accounts(client):
    register(client, "a@example.com")
    register(client, "b@example.com")
    for _ in range(settings.login_throttle_email_max_failures):
        client.post("/api/auth/login", json={"email": "a@example.com", **WRONG})
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 429
    assert client.post("/api/auth/login", json={"email": "b@example.com", "password": PASSWORD}).status_code == 200


def test_successful_login_resets_the_failure_count(client):
    register(client, "a@example.com")
    for _ in range(settings.login_throttle_email_max_failures - 1):
        client.post("/api/auth/login", json={"email": "a@example.com", **WRONG})
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": PASSWORD}).status_code == 200
    for _ in range(settings.login_throttle_email_max_failures - 1):
        r = client.post("/api/auth/login", json={"email": "a@example.com", **WRONG})
        assert r.status_code == 401  # still below threshold again, not 429


def test_many_different_emails_from_one_ip_lock_that_ip_but_not_other_ips(client, monkeypatch):
    """backend.md §2 correction: request.client.host behind a proxy is the proxy's own address, so an
    attacker spraying many different (nonexistent) emails from one IP must lock out that IP without
    locking out a genuine user logging in from a different IP. Requires a trusted proxy hop (simulated
    here) -- see test_spoofed_x_forwarded_for_is_ignored_with_no_trusted_proxy for the default (0) case."""
    monkeypatch.setattr(settings, "trusted_proxy_count", 1)
    register(client, "victim@example.com")
    attacker_ip = {"X-Forwarded-For": "9.9.9.9"}
    for i in range(settings.login_throttle_ip_max_failures):
        r = client.post(
            "/api/auth/login",
            json={"email": f"nobody{i}@example.com", **WRONG},
            headers=attacker_ip,
        )
        assert r.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"email": "one-more-nobody@example.com", **WRONG},
        headers=attacker_ip,
    )
    assert locked.status_code == 429

    other_ip = {"X-Forwarded-For": "1.1.1.1"}
    ok = client.post(
        "/api/auth/login",
        json={"email": "victim@example.com", "password": PASSWORD},
        headers=other_ip,
    )
    assert ok.status_code == 200


def test_ip_threshold_is_higher_than_email_threshold(client):
    assert settings.login_throttle_ip_max_failures > settings.login_throttle_email_max_failures


def test_spoofed_x_forwarded_for_is_ignored_with_no_trusted_proxy(client):
    """TRUSTED_PROXY_COUNT defaults to 0 (fail closed): with no real proxy in front, X-Forwarded-For is
    fully attacker-supplied, so an attacker must not be able to dodge IP-scoped throttling by claiming
    a fake IP in that header -- every request must still be charged to the real TCP peer."""
    assert settings.trusted_proxy_count == 0
    register(client, "victim@example.com")

    for i in range(settings.login_throttle_ip_max_failures):
        r = client.post(
            "/api/auth/login",
            json={"email": f"nobody{i}@example.com", **WRONG},
            headers={"X-Forwarded-For": f"6{i}.6{i}.6{i}.6{i}"},  # a different claimed IP every time
        )
        assert r.status_code == 401

    # The real (unspoofable) peer is now locked, regardless of what X-Forwarded-For claims.
    locked = client.post(
        "/api/auth/login",
        json={"email": "victim@example.com", "password": PASSWORD},
        headers={"X-Forwarded-For": "1.2.3.4"},
    )
    assert locked.status_code == 429
