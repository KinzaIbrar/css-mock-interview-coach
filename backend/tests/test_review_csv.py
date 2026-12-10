import csv
import json

import pytest

from app.rag import DatasetError, QuestionRecord
from app.rag.review import export_csv, filename_for_subject, import_csv
from tests.test_dataset_validation import good


def _full(**overrides) -> dict:
    """A `good()` record with every v2 field explicitly present (as a real migrated file has), not
    relying on pydantic defaults -- matches what `app.rag.review.export_csv` actually reads off disk."""
    return QuestionRecord.model_validate(good(**overrides)).model_dump()


@pytest.fixture()
def bank_dir(tmp_path):
    d = tmp_path / "bank"
    d.mkdir()
    (d / "english.json").write_text(
        json.dumps(
            {
                "meta": {},
                "questions": [
                    _full(id="zz-001"),
                    _full(
                        id="zz-002",
                        question="Describe the structure of the federal civil service of Pakistan in detail.",
                    ),
                ],
            }
        ),
        encoding="utf-8",
    )
    return d


def test_filename_for_subject_known_and_fallback():
    assert filename_for_subject("Pakistan Affairs") == "pakistan_affairs.json"
    assert filename_for_subject("Political Science") == "political_science.json"


def test_export_writes_one_row_per_question(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    n = export_csv(bank_dir, out)
    assert n == 2
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2
    assert {r["id"] for r in rows} == {"zz-001", "zz-002"}
    assert rows[0]["important_concepts"] == "validator|record|valid"


def test_dry_run_import_of_unchanged_export_does_not_touch_disk(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    export_csv(bank_dir, out)
    before = (bank_dir / "english.json").read_text(encoding="utf-8")
    created, updated = import_csv(out, bank_dir, write=False)
    assert created == []
    assert set(updated) == {"zz-001", "zz-002"}
    assert (bank_dir / "english.json").read_text(encoding="utf-8") == before  # untouched: no --write


def test_import_with_write_applies_a_reviewed_edit(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    export_csv(bank_dir, out)
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        if row["id"] == "zz-001":
            row["review_status"] = "reviewed"
            row["reviewed_by"] = "Ayesha"
            row["reviewed_on"] = "2026-12-01"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    created, updated = import_csv(out, bank_dir, write=True)
    assert created == []
    assert set(updated) == {"zz-001", "zz-002"}

    data = json.loads((bank_dir / "english.json").read_text(encoding="utf-8"))
    by_id = {q["id"]: q for q in data["questions"]}
    assert by_id["zz-001"]["review_status"] == "reviewed"
    assert by_id["zz-001"]["reviewed_by"] == "Ayesha"
    assert by_id["zz-002"]["review_status"] == "draft"  # untouched


def test_import_rejects_invalid_rows_without_writing(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    export_csv(bank_dir, out)
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rows[0]["difficulty"] = "extreme"
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    before = (bank_dir / "english.json").read_text(encoding="utf-8")
    with pytest.raises(DatasetError):
        import_csv(out, bank_dir, write=True)
    assert (bank_dir / "english.json").read_text(encoding="utf-8") == before


def test_import_of_a_new_id_creates_it_in_the_mapped_file(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    export_csv(bank_dir, out)
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    new_row = dict(rows[0])
    new_row.update(
        id="zz-003",
        subject="Pakistan Affairs",
        question="A brand new question about the federal structure of Pakistan explained fully?",
    )
    rows.append(new_row)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    created, updated = import_csv(out, bank_dir, write=True)
    assert created == ["zz-003"]
    assert set(updated) == {"zz-001", "zz-002"}
    new_file = bank_dir / "pakistan_affairs.json"
    assert new_file.exists()
    data = json.loads(new_file.read_text(encoding="utf-8"))
    assert data["questions"][0]["id"] == "zz-003"


def test_ai_checked_on_and_notes_round_trip_through_csv(bank_dir, tmp_path):
    out = tmp_path / "out.csv"
    export_csv(bank_dir, out)
    with out.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["ai_checked_on"] == ""  # not yet AI-checked in the fixture bank
    for row in rows:
        if row["id"] == "zz-001":
            row["ai_checked_on"] = "2026-12-10"
            row["ai_check_notes"] = "Checked claim against source X, dated Y; fixed one-sided wording."
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    import_csv(out, bank_dir, write=True)
    data = json.loads((bank_dir / "english.json").read_text(encoding="utf-8"))
    by_id = {q["id"]: q for q in data["questions"]}
    assert by_id["zz-001"]["ai_checked_on"] == "2026-12-10"
    assert by_id["zz-001"]["ai_check_notes"] == "Checked claim against source X, dated Y; fixed one-sided wording."
    assert by_id["zz-001"]["review_status"] == "draft"  # AI check never advances review_status
    assert by_id["zz-002"]["ai_checked_on"] is None
