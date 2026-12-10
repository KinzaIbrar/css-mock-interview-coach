from starlette.requests import Request

from app.core.config import settings
from app.core.network import get_client_ip


def _request(xff: str | None, peer: str = "198.51.100.7") -> Request:
    headers = [(b"x-forwarded-for", xff.encode())] if xff else []
    scope = {"type": "http", "headers": headers, "client": (peer, 12345)}
    return Request(scope)


def test_default_trusted_proxy_count_is_zero():
    """Fail closed: with no proxy configured, X-Forwarded-For must never be trusted."""
    assert settings.trusted_proxy_count == 0


def test_spoofed_header_is_ignored_when_no_proxy_is_trusted(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_count", 0)
    req = _request("1.2.3.4", peer="198.51.100.7")
    assert get_client_ip(req) == "198.51.100.7"  # the real TCP peer, not the attacker-supplied header


def test_header_is_used_for_one_trusted_hop(monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_count", 1)
    req = _request("203.0.113.9", peer="10.0.0.1")  # peer is the trusted edge proxy itself
    assert get_client_ip(req) == "203.0.113.9"


def test_only_the_nth_from_right_entry_is_trusted(monkeypatch):
    """A client-supplied prefix before the trusted proxies' own entries must be ignored."""
    monkeypatch.setattr(settings, "trusted_proxy_count", 1)
    req = _request("attacker-fake-ip, 203.0.113.9", peer="10.0.0.1")
    assert get_client_ip(req) == "203.0.113.9"


def test_falls_back_to_peer_when_header_is_missing():
    req = _request(None, peer="198.51.100.7")
    assert get_client_ip(req) == "198.51.100.7"
