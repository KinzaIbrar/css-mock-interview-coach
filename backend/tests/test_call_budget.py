"""LLM call budget (specs/agent.md §2): per main answer, exactly 1 evaluation call; per completed
interview, exactly 1 feedback call. Question selection, board-member routing, greetings, transitions
and the closing remark are all template/rule-based and must add zero calls -- this test is what
actually proves that for both session types."""

from app.agents import runtime

from tests.conftest import GOOD_ANSWER, auth, register
from tests.fakes import FakeProvider
from tests.test_board_panel import start_board_panel


def headers(client):
    return auth(register(client, "budget@example.com", "Budget User"))


def _run(client, headers, iid: int, n: int):
    for i in range(n):
        r = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": GOOD_ANSWER}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["follow_up_question"] is None  # the fake never proposes one (follow_up="" default)
        r = client.post("/api/interviews/next", json={"interview_id": iid}, headers=headers)
        assert r.status_code == 200, r.text
    r = client.post("/api/interviews/complete", json={"interview_id": iid}, headers=headers)
    assert r.status_code == 200, r.text


def test_subject_practice_five_questions_costs_exactly_six_calls(full_client, monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(runtime, "get_provider", lambda: fake)
    h = headers(full_client)
    r = full_client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 5, "duration_minutes": 30},
        headers=h,
    )
    assert r.status_code == 201, r.text
    iid = r.json()["interview"]["id"]
    _run(full_client, h, iid, 5)
    assert len(fake.calls) == 6  # 5 evaluations + 1 feedback


def test_board_panel_five_questions_also_costs_exactly_six_calls(full_client, monkeypatch):
    """Board panel mixes css_subject_v1 and css_viva_v1 rubrics across the same 5 answers; routing,
    the Chair's greeting, inter-speaker transitions and the closing remark must still add zero calls."""
    fake = FakeProvider()
    monkeypatch.setattr(runtime, "get_provider", lambda: fake)
    h = headers(full_client)
    s = start_board_panel(full_client, h, n=5, with_introduction=True)
    iid = s["interview"]["id"]
    full_client.post("/api/interviews/introduction", json={"interview_id": iid, "answer_text": "I am a candidate."}, headers=h)
    _run(full_client, h, iid, 5)
    assert len(fake.calls) == 6  # 5 evaluations (either rubric) + 1 feedback -- same budget as subject_practice
