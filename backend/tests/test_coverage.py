import json

from app.rag.coverage import CATEGORY_TARGETS, TOTAL_TARGET, main as coverage_main
from tests.test_dataset_validation import good


def test_targets_match_specs_dataset_md_section_2():
    assert TOTAL_TARGET == 890
    assert CATEGORY_TARGETS == {
        "viva_personal": 120,
        "viva_situational": 120,
        "compulsory_subject": 240,
        "governance": 80,
        "ir": 80,
        "optional_subject": 250,
    }


def test_coverage_report_counts_a_small_fixture_dataset(tmp_path, capsys):
    items = [
        good(id="zz-001", subject="English", difficulty="easy", category="compulsory_subject"),
        good(
            id="zz-002", subject="English", difficulty="medium", category="compulsory_subject",
            question="Describe the structure of the federal civil service of Pakistan in detail.",
        ),
        good(
            id="zz-003",
            subject="Service group preference",
            difficulty="hard",
            category="viva_personal",
            syllabus_ref="",
            question="Why do you want to join the civil service and which group would you prefer?",
        ),
    ]
    f = tmp_path / "fixture.json"
    f.write_text(json.dumps({"questions": items}), encoding="utf-8")

    assert coverage_main(["coverage", str(f)]) == 0
    out = capsys.readouterr().out
    assert "Total questions: 3 / 890" in out
    assert "compulsory_subject: 2 / 240" in out
    assert "viva_personal: 1 / 120" in out
    assert "English: 2 / 40" in out
    assert "draft: 3" in out


def test_coverage_exits_1_on_invalid_dataset(tmp_path, capsys):
    f = tmp_path / "bad.json"
    f.write_text(json.dumps({"questions": [good(difficulty="extreme")]}), encoding="utf-8")
    assert coverage_main(["coverage", str(f)]) == 1


def test_coverage_counts_an_expired_time_sensitive_reviewed_record_as_draft(tmp_path, capsys):
    items = [
        good(
            id="zz-010",
            review_status="reviewed",
            reviewed_by="Ayesha",
            reviewed_on="2020-01-01",
            time_sensitive=True,
            valid_as_of="2020-01-01",
        ),
    ]
    f = tmp_path / "fixture.json"
    f.write_text(json.dumps({"questions": items}), encoding="utf-8")

    assert coverage_main(["coverage", str(f)]) == 0
    out = capsys.readouterr().out
    assert "draft: 1" in out
    assert "reviewed: 0" in out
