"""In-process login-attempt throttling (backend.md §2): exponential backoff after N consecutive
failures, scoped separately by normalized email and by client IP (see app/core/network.py) so one
attacker hammering one email doesn't lock out everyone sharing their IP, and vice versa. State is a
plain module-level dict -- fine on Render's single-worker deployment (same constraint already accepted
for the Gemini cooldown, see render.yaml), reset on process restart.
"""

import threading
import time
from dataclasses import dataclass

from app.core.config import settings

_lock = threading.Lock()


@dataclass
class _Entry:
    failures: int = 0
    locked_until: float = 0.0


_state: dict[tuple[str, str], _Entry] = {}


def _backoff_seconds(failures_over_threshold: int) -> float:
    seconds = settings.login_throttle_base_seconds * (2 ** (failures_over_threshold - 1))
    return min(seconds, settings.login_throttle_cap_seconds)


def _max_failures(scope: str) -> int:
    return settings.login_throttle_email_max_failures if scope == "email" else settings.login_throttle_ip_max_failures


def seconds_locked(scope: str, key: str) -> float:
    """> 0 if this (scope, key) is currently locked out; 0.0 if it may attempt a login."""
    with _lock:
        entry = _state.get((scope, key))
        if entry is None:
            return 0.0
        remaining = entry.locked_until - time.monotonic()
        return remaining if remaining > 0 else 0.0


def record_failure(scope: str, key: str) -> None:
    with _lock:
        entry = _state.setdefault((scope, key), _Entry())
        entry.failures += 1
        over = entry.failures - _max_failures(scope) + 1
        if over >= 1:
            entry.locked_until = time.monotonic() + _backoff_seconds(over)


def record_success(scope: str, key: str) -> None:
    with _lock:
        _state.pop((scope, key), None)


def _reset_for_tests() -> None:
    with _lock:
        _state.clear()
