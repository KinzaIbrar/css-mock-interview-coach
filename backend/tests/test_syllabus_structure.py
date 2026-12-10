"""Structural self-check for the committed data/domains/css/syllabus.json.

This depends only on the committed JSON file, never on the gitignored research/colab/output/ PDF or
pdf_chunks.jsonl, so it runs the same everywhere (dev machine, CI). It's the permanent guard against the
exact bug found while planning this phase: a subject's topics being sourced from the wrong document (e.g. a
"Current Affairs" entry accidentally built from an unrelated economic-survey PDF instead of the syllabus
PDF's own "PAPER: CURRENT AFFAIRS" page). Every entry's `header` must be the literal heading text that was
matched on its own page, so checking `header` here is checking real provenance, not just shape.
"""

import json

from app.core.config import settings

SYLLABUS_PATH = settings.questions_path.parent / "syllabus.json"


def _load() -> dict:
    return json.loads(SYLLABUS_PATH.read_text(encoding="utf-8"))


def test_syllabus_file_exists():
    assert SYLLABUS_PATH.exists(), f"missing {SYLLABUS_PATH}"


def test_every_subject_has_a_real_paper_heading():
    data = _load()
    assert len(data["subjects"]) >= 50  # the FPSC syllabus lists ~52 papers
    for subj in data["subjects"]:
        header = subj["header"].upper()
        assert "PAPER:" in header, f"{subj['name']}: header has no 'PAPER:' heading: {subj['header']!r}"
        normalised_name = "".join(c for c in subj["name"].upper() if c.isalnum())
        normalised_header = "".join(c for c in header if c.isalnum())
        assert normalised_name in normalised_header, (
            f"{subj['name']}: its own name does not appear in its matched header {subj['header']!r} "
            "-- this subject's topics may have been sourced from the wrong document"
        )


def test_subject_names_are_unique():
    data = _load()
    names = [s["name"] for s in data["subjects"]]
    assert len(names) == len(set(names))


def test_topic_pages_fall_within_the_syllabus_body_and_match_their_subjects_page_range():
    data = _load()
    subjects = sorted(data["subjects"], key=lambda s: s["page"])
    for i, subj in enumerate(subjects):
        start = subj["page"]
        end = subjects[i + 1]["page"] if i + 1 < len(subjects) else 10_000
        assert 4 <= start <= 158, f"{subj['name']}: starting page {start} outside the syllabus body (4-158)"
        for topic in subj["topics"]:
            assert start <= topic["page"] < end, (
                f"{subj['name']}: topic page {topic['page']} is outside this subject's own page range "
                f"[{start}, {end}) -- it may belong to a different subject's section"
            )


def test_every_subject_has_at_least_one_topic():
    data = _load()
    for subj in data["subjects"]:
        assert subj["topics"], f"{subj['name']}: no topics extracted"


def test_source_metadata_present():
    data = _load()
    source = data["source"]
    assert source["title"]
    assert source["url"].startswith("http")
    assert source["note"]
    assert source["checked_on"]


def test_known_subjects_present_with_sane_marks():
    data = _load()
    by_name = {s["name"]: s for s in data["subjects"]}
    for name in ("Pakistan Affairs", "Current Affairs", "Islamic Studies", "English Essay",
                 "English (Precis & Composition)", "General Science & Ability"):
        assert name in by_name, f"missing expected subject {name!r}"
        assert by_name[name]["marks"] == 100
