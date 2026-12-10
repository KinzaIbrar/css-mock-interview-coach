"""CSV review round-trip (specs/dataset.md §4): export a batch for human review, import it back.

    cd backend
    .venv\\Scripts\\python -m app.rag.review export <in-path> <out.csv>
    .venv\\Scripts\\python -m app.rag.review import <in.csv> [--write]

`export` reads any dataset file or directory (a whole bank, or a single `_drafts/` batch file) and writes
one CSV row per question. `import` validates each row back into a `QuestionRecord`, re-validates the
*whole* bank (so cross-file duplicate/near-duplicate detection still runs), and -- only with `--write` --
upserts each row into its subject's file under the bank directory (dry run by default).

This tool does not implement an electronic two-person sign-off system: the "two-person rule for verified"
in specs/dataset.md §3 stays a human process. The tool only enforces the schema-level rule (QuestionRecord
already requires `reviewed_by`/`reviewed_on` for reviewed/verified, and >=1 source_ref for verified).
"""

import csv
import json
import re
import sys
from pathlib import Path

from app.core.config import settings
from app.rag.dataset import DatasetError, read_raw_items, validate_records

LIST_FIELDS = ["important_concepts", "evaluation_criteria", "follow_up_seeds", "tags"]
BOOL_FIELDS = ["is_sample", "time_sensitive", "generated_with_ai"]
COLUMNS = [
    "id", "domain", "category", "subject", "topic", "syllabus_ref", "difficulty",
    "question", "expected_answer", "important_concepts", "evaluation_criteria",
    "follow_up_seeds", "tags", "source_refs", "time_sensitive", "valid_as_of",
    "review_status", "reviewed_by", "reviewed_on", "is_sample", "generated_with_ai", "explanation",
    "ai_checked_on", "ai_check_notes",
]

# Known subject -> dataset filename (matches backend/scripts/migrate_dataset_v2.py). A subject not listed
# here (a new Phase 3 optional/viva subject) falls back to a slugified filename.
FILENAME_BY_SUBJECT = {
    "Pakistan Affairs": "pakistan_affairs.json",
    "Current Affairs": "current_affairs.json",
    "Islamic Studies": "islamic_studies.json",
    "English": "english.json",
    "General Knowledge": "general_knowledge.json",
    "Governance and Constitutional Studies": "governance_constitutional_studies.json",
    "International Relations": "international_relations.json",
}


def _slug_filename(subject: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_")
    return f"{slug}.json"


def filename_for_subject(subject: str) -> str:
    return FILENAME_BY_SUBJECT.get(subject, _slug_filename(subject))


def _row_from_item(item: dict) -> dict:
    row = {}
    for col in COLUMNS:
        v = item.get(col)
        if col in LIST_FIELDS:
            row[col] = "|".join(v or [])
        elif col == "source_refs":
            row[col] = json.dumps(v or [], ensure_ascii=False)
        elif col in BOOL_FIELDS:
            row[col] = "true" if v else "false"
        else:
            row[col] = "" if v is None else v
    return row


def _item_from_row(row: dict) -> dict:
    item: dict = {}
    for col in COLUMNS:
        raw = (row.get(col) or "").strip()
        if col in LIST_FIELDS:
            item[col] = [s.strip() for s in raw.split("|") if s.strip()]
        elif col == "source_refs":
            item[col] = json.loads(raw) if raw else []
        elif col in BOOL_FIELDS:
            item[col] = raw.lower() in ("true", "1", "yes")
        elif col in ("valid_as_of", "reviewed_by", "reviewed_on", "ai_checked_on"):
            item[col] = raw or None
        else:
            item[col] = raw
    return item


def export_csv(in_path: Path, out_csv: Path) -> int:
    items = read_raw_items(in_path)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for item in items:
            writer.writerow(_row_from_item(item))
    return len(items)


def _load_bank(bank_dir: Path) -> dict[str, tuple[Path, dict]]:
    """id -> (file it currently lives in, raw dict)."""
    by_id: dict[str, tuple[Path, dict]] = {}
    for f in sorted(bank_dir.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        for item in data.get("questions", []):
            by_id[item["id"]] = (f, item)
    return by_id


def import_csv(csv_path: Path, bank_dir: Path, write: bool) -> tuple[list[str], list[str]]:
    """Returns (created_ids, updated_ids). Raises DatasetError if the resulting bank would be invalid."""
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = [_item_from_row(r) for r in csv.DictReader(f)]

    existing = _load_bank(bank_dir)
    created, updated = [], []
    target_files: dict[Path, dict[str, dict]] = {}  # file -> {id: item}, pre-populated with current content
    for file, item in existing.values():
        target_files.setdefault(file, {})[item["id"]] = item

    for row in rows:
        qid = row["id"]
        if qid in existing:
            old_file, _ = existing[qid]
            target_files[old_file][qid] = row
            updated.append(qid)
        else:
            new_file = bank_dir / filename_for_subject(row["subject"])
            target_files.setdefault(new_file, {})[qid] = row
            created.append(qid)

    all_items = [item for items in target_files.values() for item in items.values()]
    report = validate_records(all_items)
    if not report.ok:
        raise DatasetError(report.errors)

    if write:
        for file, items_by_id in target_files.items():
            file.parent.mkdir(parents=True, exist_ok=True)
            meta = {}
            if file.exists():
                meta = json.loads(file.read_text(encoding="utf-8")).get("meta", {})
            ordered = sorted(items_by_id.values(), key=lambda i: i["id"])
            file.write_text(
                json.dumps({"meta": meta, "questions": ordered}, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
    return created, updated


def main(argv: list[str]) -> int:
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd = argv[1]
    if cmd == "export":
        in_path, out_csv = Path(argv[2]), Path(argv[3])
        n = export_csv(in_path, out_csv)
        print(f"Exported {n} question(s) to {out_csv}")
        return 0
    if cmd == "import":
        csv_path = Path(argv[2])
        write = "--write" in argv[3:]
        try:
            created, updated = import_csv(csv_path, settings.questions_path, write=write)
        except DatasetError as exc:
            print("Import rejected -- the resulting bank would be invalid:")
            print("\n".join(f"  - {e}" for e in exc.errors))
            return 1
        mode = "Wrote" if write else "(dry run) Would write"
        print(f"{mode}: {len(created)} new, {len(updated)} updated.")
        if created:
            print("  new:", ", ".join(created))
        if updated:
            print("  updated:", ", ".join(updated))
        if not write:
            print("Re-run with --write to apply.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
