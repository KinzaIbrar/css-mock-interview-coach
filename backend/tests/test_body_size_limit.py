"""Request body-size-limit middleware (backend.md §3): oversized bodies are rejected with 413 before
any route handler (and so before any Pydantic field validation) runs."""

from app.core.config import settings


def test_oversized_body_is_rejected_with_413(client, monkeypatch):
    monkeypatch.setattr(settings, "max_request_body_bytes", 200)
    huge = "x" * 10_000
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "correct-horse-battery", "full_name": huge})
    assert r.status_code == 413


def test_normal_sized_body_still_works(client, monkeypatch):
    monkeypatch.setattr(settings, "max_request_body_bytes", 200)
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "correct-horse-battery", "full_name": "A Normal Name"})
    assert r.status_code == 201
