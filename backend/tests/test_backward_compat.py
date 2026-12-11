"""Old-interview guarantee (Phase 2 plan §3): an interview that references a question by its DB
primary key must keep resolving -- and keep building a report -- after the dataset is reseeded
(as happens on every app startup, `app/main.py::init_db`), because the v2 migration never changes any
`source_id` and seeding always upserts by `source_id`, never deletes/recreates a row.
"""

from app.core.config import settings
from app.models.answer import Answer
from app.models.evaluation import Evaluation
from app.models.feedback import Feedback
from app.models.interview import Interview
from app.models.question import Question
from app.models.user import User
from app.rag import load_dataset
from app.services import report_service
from app.services.interview_service import get_detail
from app.services.question_service import seed_questions


def _make_completed_interview(db, user: User, question: Question) -> Interview:
    interview = Interview(
        user_id=user.id,
        subject=question.subject,
        difficulty=question.difficulty,
        num_questions=1,
        duration_minutes=30,
        mode="mock",
        status="completed",
        current_index=0,
        question_ids=[question.id],
    )
    db.add(interview)
    db.flush()
    answer = Answer(interview_id=interview.id, question_id=question.id, order_index=0, answer_text="My answer.")
    db.add(answer)
    db.flush()
    db.add(
        Evaluation(
            answer_id=answer.id,
            scores={
                "constitutional_understanding": 6.0, "analytical_depth": 6.0,
                "subject_expertise": 6.0, "policy_awareness": 6.0,
            },
            overall=6.0,
            strengths=["Clear structure"],
            weaknesses=["Could cite more examples"],
            missing_info=[],
            source="dev_heuristic",
            is_ai_generated=False,
        )
    )
    db.add(
        Feedback(
            interview_id=interview.id,
            summary="Solid attempt overall.",
            improvements=["Add more examples"],
            model_answers=[],
            revision_topics=[question.topic],
            source="dev_rules",
            is_ai_generated=False,
        )
    )
    interview.overall_score = 6.0
    db.commit()
    db.refresh(interview)
    return interview


def test_interview_and_report_survive_a_reseed(full_db_session):
    with full_db_session() as db:
        question = db.query(Question).filter_by(source_id="pa-001").one()
        question_pk = question.id
        user = User(email="backcompat@example.com", full_name="Back Compat", hashed_password="x", preferences={})
        db.add(user)
        db.flush()
        interview = _make_completed_interview(db, user, question)
        interview_id = interview.id

        # Simulate what happens on every app startup: the dataset is reseeded (app/main.py::init_db).
        reseeded = seed_questions(db, settings.questions_path)
        assert reseeded == len(load_dataset(settings.questions_path))

        # The same question row, same primary key -- never deleted/recreated.
        same_question = db.query(Question).filter_by(source_id="pa-001").one()
        assert same_question.id == question_pk

        # The interview and its answer still resolve, with the real question text intact.
        detail = get_detail(db, user, interview_id)
        assert detail.interview.id == interview_id
        assert detail.report_available is True

        report = report_service.build_report(db, db.get(Interview, interview_id))
        assert report is not None
        assert len(report.questions) == 1
        assert report.questions[0].question == question.text
