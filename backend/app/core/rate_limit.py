"""Per-user AI rate limits (backend.md §3): answers/min and interviews/day, in-process rolling-window
state -- same reusable pattern as app/core/throttle.py (module-level dict + threading.Lock, fine on
Render's single-worker deployment, reset on process restart), but keyed by user id with a sliding window
of timestamps rather than a failure counter. Protects against scripted answer/interview spam burning
Gemini quota (safety.md §1's "quota abuse / cost" threat), not against Gemini's own quota state -- that
is handled separately and never blocks the app (see app.agents.runtime.ai_availability).
"""

import threading
import time
from collections import deque

from app.core.config import settings

_lock = threading.Lock()
_answer_events: dict[int, deque] = {}
_interview_events: dict[int, deque] = {}

_MINUTE = 60.0
_DAY = 86400.0


def _prune(dq: deque, now: float, window: float) -> None:
    while dq and now - dq[0] > window:
        dq.popleft()


def answer_wait_seconds(user_id: int) -> float:
    """0.0 if the user may submit another answer right now; otherwise seconds until the next slot opens."""
    now = time.monotonic()
    with _lock:
        dq = _answer_events.setdefault(user_id, deque())
        _prune(dq, now, _MINUTE)
        if len(dq) >= settings.max_answers_per_minute:
            return _MINUTE - (now - dq[0])
        return 0.0


def record_answer_submitted(user_id: int) -> None:
    now = time.monotonic()
    with _lock:
        _answer_events.setdefault(user_id, deque()).append(now)


def interview_wait_seconds(user_id: int) -> float:
    """0.0 if the user may start another interview right now; otherwise seconds until the next slot opens."""
    now = time.monotonic()
    with _lock:
        dq = _interview_events.setdefault(user_id, deque())
        _prune(dq, now, _DAY)
        if len(dq) >= settings.max_interviews_per_day:
            return _DAY - (now - dq[0])
        return 0.0


def record_interview_started(user_id: int) -> None:
    now = time.monotonic()
    with _lock:
        _interview_events.setdefault(user_id, deque()).append(now)


def _reset_for_tests() -> None:
    with _lock:
        _answer_events.clear()
        _interview_events.clear()
