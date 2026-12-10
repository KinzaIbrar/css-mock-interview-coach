"""PII masking before every LLM call (safety.md §4): CNIC, Pakistani phone numbers, emails. Masked only
on the copy sent to the LLM; the stored answer is never touched; the API response says when something
was masked."""

import pytest

from app.agents import runtime
from app.agents.evaluation_agent import EvaluationAgent
from app.models.question import Question
from app.prompts.common import mask_pii
from tests.conftest import register
from tests.fakes import FakeProvider

CNIC = "42101-1234567-1"
PHONE = "0300-1234567"
EMAIL = "candidate@example.com"


@pytest.fixture()
def question(db_session):
    with db_session() as db:
        yield db.query(Question).filter_by(source_id="pa-002").one()


@pytest.fixture()
def provider(monkeypatch):
    p = FakeProvider()
    monkeypatch.setattr(runtime, "get_provider", lambda: p)
    return p


# ===================================================================== unit: mask_pii itself
def test_mask_pii_masks_a_cnic():
    masked, changed = mask_pii(f"My CNIC is {CNIC}.")
    assert changed is True
    assert CNIC not in masked
    assert "[REDACTED-CNIC]" in masked


def test_mask_pii_masks_a_phone_number():
    masked, changed = mask_pii(f"Call me on {PHONE}.")
    assert changed is True
    assert PHONE not in masked
    assert "[REDACTED-PHONE]" in masked


def test_mask_pii_masks_an_email():
    masked, changed = mask_pii(f"Reach me at {EMAIL}.")
    assert changed is True
    assert EMAIL not in masked
    assert "[REDACTED-EMAIL]" in masked


def test_mask_pii_masks_all_three_at_once():
    text = f"CNIC {CNIC}, phone {PHONE}, email {EMAIL}"
    masked, changed = mask_pii(text)
    assert changed is True
    assert CNIC not in masked and PHONE not in masked and EMAIL not in masked


def test_mask_pii_leaves_clean_text_unchanged():
    text = "This answer has no personal identifiers in it at all."
    masked, changed = mask_pii(text)
    assert changed is False
    assert masked == text


def test_mask_pii_handles_empty_text():
    assert mask_pii("") == ("", False)


# ===================================================================== end-to-end: EvaluationAgent
def test_evaluate_masks_cnic_in_the_answer_before_the_llm_call(question, provider):
    outcome = EvaluationAgent().evaluate(question, f"I was issued CNIC {CNIC} last year.")
    prompt_text = provider.eval_calls[0]["prompt"]
    assert CNIC not in prompt_text
    assert "[REDACTED-CNIC]" in prompt_text
    assert outcome.pii_masked is True


def test_evaluate_masks_phone_and_email_in_the_answer(question, provider):
    outcome = EvaluationAgent().evaluate(question, f"Contact me at {PHONE} or {EMAIL} for more details.")
    prompt_text = provider.eval_calls[0]["prompt"]
    assert PHONE not in prompt_text and EMAIL not in prompt_text
    assert outcome.pii_masked is True


def test_evaluate_masks_pii_in_the_introduction(question, provider):
    EvaluationAgent().evaluate(question, "A clean answer with no PII.", introduction=f"My CNIC is {CNIC}.")
    prompt_text = provider.eval_calls[0]["prompt"]
    assert CNIC not in prompt_text


def test_evaluate_masks_pii_in_a_follow_up_reply(question, provider):
    EvaluationAgent().evaluate(
        question, "A clean original answer.", follow_up=("What is your contact?", f"Email me at {EMAIL}"), reply_only=True
    )
    prompt_text = provider.eval_calls[0]["prompt"]
    assert EMAIL not in prompt_text


def test_evaluate_without_pii_reports_pii_masked_false(question, provider):
    outcome = EvaluationAgent().evaluate(question, "A perfectly clean answer with no personal data.")
    assert outcome.pii_masked is False


def test_dev_heuristic_fallback_scores_the_real_unmasked_text(question, monkeypatch):
    """The fallback never calls an LLM, so masking must NOT apply to it -- it should still score the
    candidate's real words, not a redacted placeholder."""
    monkeypatch.setattr(runtime, "get_provider", lambda: None)
    outcome = EvaluationAgent().evaluate(question, f"My email is {EMAIL} but this is a long, substantive answer.")
    assert outcome.source == "dev_heuristic"
    assert outcome.pii_masked is False


# ===================================================================== API-level: stored answer untouched
def test_stored_answer_keeps_the_raw_pii_while_the_response_flags_masking(client, db_session, monkeypatch):
    p = FakeProvider()
    monkeypatch.setattr(runtime, "get_provider", lambda: p)
    token = register(client, "masking@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    s = client.post(
        "/api/interviews/start",
        json={"subject": "Pakistan Affairs", "difficulty": "mixed", "num_questions": 1, "duration_minutes": 30},
        headers=headers,
    )
    assert s.status_code == 201
    iid = s.json()["interview"]["id"]
    answer_text = f"The Lahore Resolution was significant. My CNIC is {CNIC} for reference."
    r = client.post("/api/interviews/answer", json={"interview_id": iid, "answer_text": answer_text}, headers=headers)
    assert r.status_code == 200
    assert r.json()["pii_masked"] is True
    assert CNIC not in p.eval_calls[0]["prompt"]
    with db_session() as db:
        from app.models.answer import Answer

        stored = db.query(Answer).filter_by(interview_id=iid, order_index=0).one()
        assert stored.answer_text == answer_text  # the stored copy keeps the raw, unmasked text
        assert CNIC in stored.answer_text
