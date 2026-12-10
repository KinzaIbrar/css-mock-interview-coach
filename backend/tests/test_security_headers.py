"""Security-headers middleware (backend.md §4): baseline headers on every response, HSTS only in production."""

from app.core.config import settings


def test_baseline_security_headers_are_present(client):
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Permissions-Policy" in r.headers


def test_hsts_absent_outside_production(client):
    assert not settings.is_production
    r = client.get("/api/health")
    assert "Strict-Transport-Security" not in r.headers


def test_hsts_present_in_production(client, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    r = client.get("/api/health")  # the `client` fixture never runs lifespan, so the JWT-secret check is not triggered
    assert r.headers["Strict-Transport-Security"] == "max-age=63072000; includeSubDomains"


def test_security_headers_present_on_an_error_response_too(client, monkeypatch):
    """A 413 from the inner body-size middleware must still get the outer headers (and CORS)."""
    monkeypatch.setattr(settings, "max_request_body_bytes", 10)
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "x", "full_name": "x" * 1000})
    assert r.status_code == 413
    assert r.headers["X-Content-Type-Options"] == "nosniff"
