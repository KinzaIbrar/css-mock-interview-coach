"""Default-session practice-drafts behaviour (Phase 2 plan §6, specs/dataset.md §3).

State A (today): every question is `draft`; default sessions must still start, labelled. State B
(future): once a subject/difficulty has enough reviewed/verified questions, default sessions switch to
reviewed-only automatically, per subject -- with no flag flip. Both states, plus the explicit overrides,
are tested here directly against `interview_service.start_interview`.
"""

import pytest
from fastapi import HTTPException

from app.core.constants import PRACTICE_DRAFTS_NOTICE
from app.models.interview import Interview
from app.models.question import Question
from app.models.user import User
from app.schemas.interview import StartInterviewRequest
from app.services.interview_service import start_interview

SUBJECT = "English"


def _make_user(db) -> User:
    u = User(email=f"u{id(object())}@example.com", full_name="U", hashed_password="x", preferences={})
    db.add(u)
    db.flush()
    return u


def _make_question(db, source_id: str, review_status: str, difficulty: str = "easy") -> Question:
    q = Question(
        source_id=source_id,
        subject=SUBJECT,
        topic="Grammar",
        difficulty=difficulty,
        text=f"Question {source_id}?",
        reference_answer="A full reference answer with enough detail to be usable.",
        keywords=["grammar", "test", "concept"],
        evaluation_criteria=["Mentions grammar", "Is coherent"],
        tags=["grammar"],
        explanation="Tests grammar.",
        is_sample=True,
        domain="css",
        category="compulsory_subject",
        syllabus_ref="FPSC CE-2016+ syllabus — English",
        review_status=review_status,
    )
    db.add(q)
    return q


def test_state_a_all_draft_bank_falls_back_automatically(db_session):
    with db_session() as db:
        for i in range(3):
            _make_question(db, f"en-draft-{i}", "draft")
        db.commit()
        user = _make_user(db)
        db.commit()

        req = StartInterviewRequest(subject=SUBJECT, difficulty="easy", num_questions=2, mode="mock")
        res = start_interview(db, user, req)
        assert res.contains_draft_questions is True
        assert res.practice_drafts_notice == PRACTICE_DRAFTS_NOTICE


def test_state_b_enough_reviewed_switches_automatically(db_session):
    with db_session() as db:
        for i in range(3):
            _make_question(db, f"en-rev-{i}", "reviewed")
        for i in range(3):
            _make_question(db, f"en-draft-{i}", "draft")
        db.commit()
        user = _make_user(db)
        db.commit()

        req = StartInterviewRequest(subject=SUBJECT, difficulty="easy", num_questions=2, mode="mock")
        res = start_interview(db, user, req)
        assert res.contains_draft_questions is False
        assert res.practice_drafts_notice is None
        chosen_ids = db.get(Interview, res.interview.id).question_ids
        chosen = db.query(Question).filter(Question.id.in_(chosen_ids)).all()
        assert all(q.review_status == "reviewed" for q in chosen)


def test_sibling_subject_without_reviewed_content_still_falls_back(db_session):
    with db_session() as db:
        for i in range(3):
            _make_question(db, f"en-rev-{i}", "reviewed")
        db.commit()
        other = Question(
            source_id="pa-draft-0", subject="Pakistan Affairs", topic="History", difficulty="easy",
            text="Q?", reference_answer="A full reference answer with enough detail to be usable.",
            keywords=["a", "b", "c"], evaluation_criteria=["x", "y"], tags=["t"], explanation="e",
            is_sample=True, domain="css", category="compulsory_subject",
            syllabus_ref="FPSC CE-2016+ syllabus — Pakistan Affairs", review_status="draft",
        )
        db.add(other)
        db.commit()
        user = _make_user(db)
        db.commit()

        req = StartInterviewRequest(subject="Pakistan Affairs", difficulty="easy", num_questions=1, mode="mock")
        res = start_interview(db, user, req)
        assert res.contains_draft_questions is True


def test_explicit_false_rejects_when_not_enough_reviewed(db_session):
    with db_session() as db:
        _make_question(db, "en-draft-0", "draft")
        db.commit()
        user = _make_user(db)
        db.commit()

        req = StartInterviewRequest(
            subject=SUBJECT, difficulty="easy", num_questions=1, mode="mock", practice_drafts=False
        )
        with pytest.raises(HTTPException) as exc:
            start_interview(db, user, req)
        assert exc.value.status_code == 400
        assert "reviewed question" in exc.value.detail


def test_explicit_true_always_includes_drafts(db_session):
    with db_session() as db:
        for i in range(3):
            _make_question(db, f"en-rev-{i}", "reviewed")
        for i in range(3):
            _make_question(db, f"en-draft-{i}", "draft")
        db.commit()
        user = _make_user(db)
        db.commit()

        # Request every English/easy question there is (ours plus whatever the shared legacy fixture
        # seeds): with the full pool selected, a draft is *necessarily* included, making the assertion
        # deterministic regardless of the selection algorithm's ordering.
        total = db.query(Question).filter_by(subject=SUBJECT, difficulty="easy").count()
        req = StartInterviewRequest(
            subject=SUBJECT, difficulty="easy", num_questions=total, mode="mock", practice_drafts=True
        )
        res = start_interview(db, user, req)
        assert res.contains_draft_questions is True
