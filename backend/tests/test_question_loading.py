import json

import pytest

from app.core.config import settings
from app.models.question import Question
from app.rag import DatasetError, load_dataset
from app.services.question_service import seed_questions
from tests.test_dataset_validation import good


def test_seed_loads_every_record_with_all_fields(full_db_session):
    expected_total = len(load_dataset(settings.questions_path))
    with full_db_session() as db:
        assert db.query(Question).count() == expected_total
        q = db.query(Question).filter_by(source_id="pa-002").one()
        assert q.subject == "Pakistan Affairs" and q.difficulty == "medium"
        assert q.reference_answer.startswith("Passed by the first Constituent Assembly")  # expected_answer
        assert "objectives resolution" in q.keywords  # important_concepts
        assert len(q.evaluation_criteria) >= 2 and q.tags and q.explanation
        assert q.is_sample is True
        # schema v2 fields (specs/dataset.md §3)
        assert q.domain == "css"
        assert q.category == "compulsory_subject"
        assert q.syllabus_ref == "FPSC CE-2016+ syllabus — Pakistan Affairs"
        assert q.review_status == "draft"
        assert q.generated_with_ai is False
        assert q.follow_up_seeds == [] and q.source_refs == []


def test_seed_maps_every_v2_field(db_session, tmp_path):
    f = tmp_path / "q.json"
    item = good(
        category="governance",
        syllabus_ref="FPSC CE-2016+ syllabus — Pakistan Affairs §I",
        follow_up_seeds=["Can you give an example?"],
        source_refs=[{"title": "Constitution of Pakistan 1973", "publisher": "National Assembly"}],
        review_status="verified",
        reviewed_by="Ayesha",
        reviewed_on="2026-12-01",
        generated_with_ai=True,
    )
    f.write_text(json.dumps({"questions": [item]}), encoding="utf-8")
    with db_session() as db:
        seed_questions(db, f)
        q = db.query(Question).filter_by(source_id="zz-001").one()
        assert q.category == "governance"
        assert q.syllabus_ref == "FPSC CE-2016+ syllabus — Pakistan Affairs §I"
        assert q.follow_up_seeds == ["Can you give an example?"]
        assert q.source_refs == [{"title": "Constitution of Pakistan 1973", "publisher": "National Assembly", "url": "", "page": "", "accessed": ""}]
        assert q.review_status == "verified"
        assert q.reviewed_by == "Ayesha" and q.reviewed_on == "2026-12-01"
        assert q.generated_with_ai is True


def test_expired_time_sensitive_row_downgrades_to_draft_at_seed_time(db_session, tmp_path):
    f = tmp_path / "q.json"
    item = good(
        time_sensitive=True,
        valid_as_of="2020-01-01",  # far more than 6 months old
        review_status="reviewed",
        reviewed_by="Ayesha",
        reviewed_on="2020-01-01",
    )
    f.write_text(json.dumps({"questions": [item]}), encoding="utf-8")
    with db_session() as db:
        seed_questions(db, f)
        q = db.query(Question).filter_by(source_id="zz-001").one()
        # The JSON still says "reviewed" but the DB row is downgraded -- the source file is never
        # auto-edited; a human has to re-check and bump valid_as_of.
        assert q.review_status == "draft"


def test_seed_is_idempotent(full_db_session):
    expected_total = len(load_dataset(settings.questions_path))
    with full_db_session() as db:
        assert seed_questions(db, settings.questions_path) == expected_total
        assert seed_questions(db, settings.questions_path) == expected_total
        assert db.query(Question).count() == expected_total
        assert db.query(Question.source_id).distinct().count() == expected_total


def test_reseed_updates_changed_records_in_place(db_session, tmp_path):
    f = tmp_path / "q.json"
    f.write_text(json.dumps({"questions": [good()]}), encoding="utf-8")
    with db_session() as db:
        seed_questions(db, f)
        original_id = db.query(Question).filter_by(source_id="zz-001").one().id
        f.write_text(json.dumps({"questions": [good(topic="Changed topic", tags=["new"])]}), encoding="utf-8")
        seed_questions(db, f)
        q = db.query(Question).filter_by(source_id="zz-001").one()
        assert q.id == original_id  # same row: existing interview references stay valid
        assert q.topic == "Changed topic" and q.tags == ["new"]


def test_seed_with_missing_dataset_is_tolerated(db_session, tmp_path):
    with db_session() as db:
        before = db.query(Question).count()
        assert seed_questions(db, tmp_path / "missing") == 0
        assert db.query(Question).count() == before


def test_seed_rejects_invalid_dataset_and_leaves_db_untouched(db_session, tmp_path):
    f = tmp_path / "bad.json"
    f.write_text(json.dumps({"questions": [good(difficulty="extreme")]}), encoding="utf-8")
    with db_session() as db:
        before = db.query(Question).count()
        with pytest.raises(DatasetError):
            seed_questions(db, f)
        assert db.query(Question).count() == before


def test_duplicate_detection_blocks_seeding(db_session, tmp_path):
    f = tmp_path / "dup.json"
    f.write_text(json.dumps({"questions": [good(), good(id="zz-002")]}), encoding="utf-8")  # same text
    with db_session() as db:
        with pytest.raises(DatasetError, match="duplicate"):
            seed_questions(db, f)
