"""Privacy-safe logging helpers (backend.md §7, safety.md §4): user ids are hashed before they ever
reach a log line, never logged raw alongside an email or answer text."""

import hashlib


def hash_user_id(user_id: int) -> str:
    """Deterministic, non-reversible identifier for log correlation -- never the raw user id or email."""
    return hashlib.sha256(str(user_id).encode("utf-8")).hexdigest()[:16]
