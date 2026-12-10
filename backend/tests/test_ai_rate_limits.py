"""Per-user AI rate limits (backend.md §3): answers/min and interviews/day. Module-level unit tests for
the rolling window itself (pattern from test_login_throttle.py), plus thin HTTP-level tests for the 429 +
Retry-After contract and per-user isolation."""

from app.core import rate_limit
from app.core.config import Settings, settings
from tests.conftest import GOOD_ANSWER, auth, register, start

DEFAULT_ANSWERS_PER_MINUTE = Settings.model_fields["max_answers_per_minute"].default
DEFAULT_INTERVIEWS_PER_DAY = Settings.model_fields["max_interviews_per_day"].default


def test_answer_wait_seconds_allows_up_to_the_configured_cap(monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 2)
    assert rate_limit.answer_wait_seconds(1) == 0.0
    rate_limit.record_answer_submitted(1)
    assert rate_limit.answer_wait_seconds(1) == 0.0
    rate_limit.record_answer_submitted(1)
    assert rate_limit.answer_wait_seconds(1) > 0.0


def test_answer_wait_seconds_rolls_over_after_the_window(monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 1)
    t = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: t[0])
    rate_limit.record_answer_submitted(1)
    assert rate_limit.answer_wait_seconds(1) > 0.0
    t[0] += 61.0
    assert rate_limit.answer_wait_seconds(1) == 0.0


def test_answer_wait_seconds_is_scoped_per_user(monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 1)
    rate_limit.record_answer_submitted(1)
    assert rate_limit.answer_wait_seconds(1) > 0.0
    assert rate_limit.answer_wait_seconds(2) == 0.0


def test_interview_wait_seconds_rolls_over_after_a_day(monkeypatch):
    monkeypatch.setattr(settings, "max_interviews_per_day", 1)
    t = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: t[0])
    rate_limit.record_interview_started(1)
    assert rate_limit.interview_wait_seconds(1) > 0.0
    t[0] += 86_401.0
    assert rate_limit.interview_wait_seconds(1) == 0.0


def test_answers_per_minute_limit_returns_429_with_retry_after(client, user_a, monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 1)
    s = start(client, user_a, n=3)
    iid = s["interview"]["id"]
    r1 = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=user_a)
    assert r1.status_code == 200
    client.post("/api/interviews/next", json={"interview_id": iid}, headers=user_a)
    r2 = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=user_a)
    assert r2.status_code == 429
    assert "Retry-After" in r2.headers


def test_answers_per_minute_limit_is_scoped_per_user(client, user_a, user_b, monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 1)
    s_a = start(client, user_a, n=2)
    s_b = start(client, user_b, n=2)
    r_a = client.post(
        "/api/interviews/answer", json={"interview_id": s_a["interview"]["id"], "answer_text": GOOD_ANSWER}, headers=user_a
    )
    assert r_a.status_code == 200
    r_b = client.post(
        "/api/interviews/answer", json={"interview_id": s_b["interview"]["id"], "answer_text": GOOD_ANSWER}, headers=user_b
    )
    assert r_b.status_code == 200  # user_b's budget is untouched by user_a's usage


def test_a_409_for_a_missing_follow_up_does_not_consume_an_answer_slot(client, user_a, monkeypatch):
    monkeypatch.setattr(settings, "max_answers_per_minute", 1)
    s = start(client, user_a, n=2)
    iid = s["interview"]["id"]
    r0 = client.post("/api/interviews/follow-up", json={"interview_id": iid, "answer_text": "x"}, headers=user_a)
    assert r0.status_code == 409  # no follow-up question is pending yet
    r1 = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=user_a)
    assert r1.status_code == 200  # the one allowed slot was still available


def test_interviews_per_day_limit_returns_429(client, user_a, monkeypatch):
    monkeypatch.setattr(settings, "max_interviews_per_day", 1)
    start(client, user_a, n=1)
    r2 = client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 1, "duration_minutes": 30},
        headers=user_a,
    )
    assert r2.status_code == 429
    assert "Retry-After" in r2.headers


def test_a_400_for_too_few_questions_does_not_consume_an_interview_slot(client, user_a, monkeypatch):
    monkeypatch.setattr(settings, "max_interviews_per_day", 1)
    bad = client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "hard", "num_questions": 20, "duration_minutes": 30},
        headers=user_a,
    )
    assert bad.status_code == 400  # the legacy fixture has far fewer than 20 hard Pakistan Affairs questions
    start(client, user_a, n=1)  # the one allowed slot is still available


def test_answers_per_minute_limit_fires_at_the_real_configured_default(full_client, monkeypatch):
    """Not the generous conftest test override (1000): restores the production default (10/min) and proves
    the 429 + Retry-After contract actually fires there, using the real curated dataset (41 Pakistan
    Affairs questions as of Phase 3 batch 1) so a single interview can hold enough questions to reach the cap."""
    monkeypatch.setattr(settings, "max_answers_per_minute", DEFAULT_ANSWERS_PER_MINUTE)
    headers = auth(register(full_client, "default-rate@example.com", "Default Rate"))
    s = start(full_client, headers, n=DEFAULT_ANSWERS_PER_MINUTE + 1)
    iid = s["interview"]["id"]
    for _ in range(DEFAULT_ANSWERS_PER_MINUTE):
        r = full_client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=headers)
        assert r.status_code == 200, r.text
        full_client.post("/api/interviews/next", json={"interview_id": iid}, headers=headers)
    r = full_client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=headers)
    assert r.status_code == 429
    assert "Retry-After" in r.headers


def test_interviews_per_day_limit_fires_at_the_real_configured_default(full_client, monkeypatch):
    """Same as above for the interviews/day cap (15/day default): the 16th start in the same day is rejected."""
    monkeypatch.setattr(settings, "max_interviews_per_day", DEFAULT_INTERVIEWS_PER_DAY)
    headers = auth(register(full_client, "default-rate-2@example.com", "Default Rate Two"))
    for _ in range(DEFAULT_INTERVIEWS_PER_DAY):
        start(full_client, headers, n=1)
    r = full_client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 1, "duration_minutes": 30},
        headers=headers,
    )
    assert r.status_code == 429
    assert "Retry-After" in r.headers
