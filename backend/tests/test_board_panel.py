"""Board panel interview mode (specs/agent.md §3): Chair + 2 members, category-routed, no extra LLM
calls for routing/greeting/transition/closing. Fake provider only (tests/conftest.py forces fallback by
default; no_real_llm is autouse)."""

from app.agents.panel import load_panel
from app.core.constants import CATEGORIES

from tests.conftest import GOOD_ANSWER, auth, register


def headers(client):
    return auth(register(client, "panel@example.com", "Panel User"))


def start_board_panel(client, headers, *, n=5, difficulty="mixed", with_introduction=False):
    r = client.post(
        "/api/interviews/start",
        json={
            "session_type": "board_panel",
            "difficulty": difficulty,
            "num_questions": n,
            "duration_minutes": 30,
            "with_introduction": with_introduction,
        },
        headers=headers,
    )
    assert r.status_code == 201, r.text
    return r.json()


def run_full_board_panel_interview(client, headers, *, n=5, answer=GOOD_ANSWER):
    s = start_board_panel(client, headers, n=n)
    iid = s["interview"]["id"]
    for i in range(n):
        r = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": answer}, headers=headers)
        assert r.status_code == 200, r.text
        r = client.post("/api/interviews/next", json={"interview_id": iid}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["finished"] == (i == n - 1)
    r = client.post("/api/interviews/complete", json={"interview_id": iid}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_start_board_panel_without_subject_succeeds(full_client):
    h = headers(full_client)
    s = start_board_panel(full_client, h, n=5)
    assert s["interview"]["session_type"] == "board_panel"
    assert s["interview"]["subject"] == "CSS Board Panel"
    q = s["question"]
    assert q["category"] in CATEGORIES
    assert q["board_member"] is not None
    assert q["board_member"]["id"] in {"chair", "member_a", "member_b"}


def test_subject_practice_is_unaffected_by_default(full_client):
    """session_type defaults to subject_practice; nothing changes for existing callers."""
    h = headers(full_client)
    r = full_client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 3, "duration_minutes": 30},
        headers=h,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["interview"]["session_type"] == "subject_practice"
    assert body["question"]["board_member"] is None
    assert body["question"]["speaker_transition"] is None


def test_board_panel_introduction_uses_the_chair_persona(full_client):
    h = headers(full_client)
    panel = load_panel()
    s = start_board_panel(full_client, h, n=3, with_introduction=True)
    assert s["introduction_required"] is True
    greeting = s["introduction_prompt"]["greeting"]
    assert panel.chair.name in greeting
    assert "board panel" in greeting.lower()


def test_subject_practice_introduction_is_unchanged(full_client):
    h = headers(full_client)
    r = full_client.post(
        "/api/interviews/start",
        json={
            "subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 3,
            "duration_minutes": 30, "with_introduction": True,
        },
        headers=h,
    )
    assert r.status_code == 201, r.text
    greeting = r.json()["introduction_prompt"]["greeting"]
    assert "I am your interviewer for this session" in greeting


def test_full_board_panel_run_produces_a_report_with_board_members_and_closing_remark(full_client):
    h = headers(full_client)
    report = run_full_board_panel_interview(full_client, h, n=5)
    assert report["interview"]["session_type"] == "board_panel"
    member_ids = set()
    categories = set()
    for q in report["questions"]:
        assert q["board_member"] is not None
        member_ids.add(q["board_member"]["id"])
        assert q["category"] in CATEGORIES
        categories.add(q["category"])
    assert len(member_ids) >= 2  # a 5-question round-robin across 3 people never lands on just one
    assert report["closing_remark"] is not None
    panel = load_panel()
    assert panel.chair.name in report["closing_remark"]


def test_viva_categories_are_reachable_only_through_board_panel(full_client):
    """viva_personal/viva_situational stay excluded from subject-practice setup (test_questions_api.py's
    test_meta_never_lists_a_subject_that_start_would_reject), but board panel mode can draw from them."""
    h = headers(full_client)
    report = run_full_board_panel_interview(full_client, h, n=6)
    categories = {q["category"] for q in report["questions"]}
    assert categories & {"viva_personal", "viva_situational"}


def test_board_panel_conversation_turns_name_the_asking_member(full_client):
    h = headers(full_client)
    s = start_board_panel(full_client, h, n=3)
    iid = s["interview"]["id"]
    detail = full_client.get(f"/api/interviews/{iid}", headers=h).json()
    question_turns = [t for t in detail["conversation"] if t["kind"] == "question"]
    assert question_turns and all(t["asked_by"] for t in question_turns)
