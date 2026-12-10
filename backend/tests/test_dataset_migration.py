"""Zero-content-loss check for the v1 -> v2 dataset migration (Phase 2 plan §3).

`tests/fixtures/dataset_v1_snapshot.json` is a frozen snapshot of the original `data/questions/*.json`
(schema v1), taken before that directory was removed in this phase. This test loads the real dataset
under `data/domains/css/questions/` and checks every originally migrated v1 record is still present,
unchanged except for the new v2 fields: same ids (a subset check, not set-equality -- Phase 3+ batches
add brand-new ids on top of the migrated 112, which is expected and is not migration drift), same
question/answer text, same counts per subject/difficulty *for the migrated records specifically*, every
one of them still `review_status=draft`, and the explicit category mapping from the Phase 2 plan.
"""

import json
from pathlib import Path

from app.core.config import settings
from app.rag import load_dataset

FIXTURE = Path(__file__).parent / "fixtures" / "dataset_v1_snapshot.json"

FILE_TO_CATEGORY = {
    "pakistan_affairs.json": "compulsory_subject",
    "current_affairs.json": "compulsory_subject",
    "islamic_studies.json": "compulsory_subject",
    "english.json": "compulsory_subject",
    "general_knowledge.json": "compulsory_subject",
    "governance_constitutional_studies.json": "governance",
    "international_relations.json": "ir",
}


def _snapshot() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_snapshot_fixture_has_112_records():
    assert len(_snapshot()) == 112


def test_every_v1_id_present_unchanged_in_v2():
    snapshot = _snapshot()
    v2_by_id = {r.id: r for r in load_dataset(settings.questions_path)}
    # Subset, not set-equality: every originally migrated id must still exist (none dropped, none
    # renamed), but later phases are expected to add brand-new ids on top -- that's new content, not
    # migration drift.
    assert set(snapshot) <= set(v2_by_id)


def test_every_field_byte_for_byte_unchanged():
    snapshot = _snapshot()
    v2_by_id = {r.id: r for r in load_dataset(settings.questions_path)}
    for qid, old in snapshot.items():
        new = v2_by_id[qid]
        assert new.subject == old["subject"], qid
        assert new.topic == old["topic"], qid
        assert new.difficulty == old["difficulty"], qid
        assert new.question == old["question"], qid
        assert new.expected_answer == old["expected_answer"], qid
        assert new.important_concepts == old["important_concepts"], qid
        assert new.evaluation_criteria == old["evaluation_criteria"], qid
        assert new.tags == old["tags"], qid
        assert new.explanation == old["explanation"], qid
        assert new.is_sample == old["is_sample"], qid


def test_every_migrated_record_is_draft_and_matches_category_mapping():
    snapshot = _snapshot()
    v2_by_id = {r.id: r for r in load_dataset(settings.questions_path)}
    for qid, old in snapshot.items():
        new = v2_by_id[qid]
        assert new.review_status == "draft", qid
        assert new.domain == "css", qid
        assert new.generated_with_ai is False, qid
        assert new.category == FILE_TO_CATEGORY[old["file"]], qid
        assert new.syllabus_ref.strip(), qid  # required for every one of these categories


def test_counts_per_subject_and_difficulty_unchanged():
    snapshot = _snapshot()
    v2_by_id = {r.id: r for r in load_dataset(settings.questions_path)}

    def counts(records_iter) -> dict[tuple[str, str], int]:
        out: dict[tuple[str, str], int] = {}
        for subject, difficulty in records_iter:
            out[(subject, difficulty)] = out.get((subject, difficulty), 0) + 1
        return out

    old_counts = counts((r["subject"], r["difficulty"]) for r in snapshot.values())
    # Restricted to the originally migrated ids: later-phase batches are expected to change the
    # *live* per-subject/difficulty counts (that's the point of adding content), so only the
    # migration itself -- not subsequent additions -- must leave these counts untouched.
    migrated_counts = counts((v2_by_id[qid].subject, v2_by_id[qid].difficulty) for qid in snapshot)
    assert old_counts == migrated_counts
