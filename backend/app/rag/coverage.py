"""Coverage report: counts the dataset against the targets in specs/dataset.md §2.

    cd backend
    .venv\\Scripts\\python -m app.rag.coverage            # reports on data/domains/css/questions/
    .venv\\Scripts\\python -m app.rag.coverage path.json  # a file or directory

Always exits 0 -- this is informational (progress tracking for Phase 3 content batches), not a gate; use
`app.rag.validate` for a pass/fail check.
"""

import sys
from collections import Counter
from pathlib import Path

from app.core.config import settings
from app.rag.dataset import DatasetError, is_expired, read_raw_items, validate_records

# specs/dataset.md §2 -- category -> target question count.
CATEGORY_TARGETS = {
    "viva_personal": 120,
    "viva_situational": 120,
    "compulsory_subject": 240,  # 40 each across 6 compulsory subjects
    "governance": 80,
    "ir": 80,
    "optional_subject": 250,  # phase 1: ~10 optional subjects, 25 each
}
TOTAL_TARGET = sum(CATEGORY_TARGETS.values())  # 890
DIFFICULTY_MIX_TARGET = {"easy": 0.30, "medium": 0.45, "hard": 0.25}
COMPULSORY_SUBJECTS_TARGET_EACH = 40


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else settings.questions_path
    try:
        report = validate_records(read_raw_items(path))
    except DatasetError as exc:
        print("\n".join(exc.errors))
        return 1
    if report.errors:
        print(f"{len(report.errors)} ERROR(S) -- fix with app.rag.validate before trusting this report:")
        for e in report.errors:
            print(f"  - {e}")
        return 1

    records = report.records
    total = len(records)
    print(f"Dataset: {path}")
    print(f"Total questions: {total} / {TOTAL_TARGET} target ({total / TOTAL_TARGET:.0%})\n")

    print("By category:")
    by_category = Counter(r.category for r in records)
    for category, target in CATEGORY_TARGETS.items():
        n = by_category.get(category, 0)
        print(f"  {category}: {n} / {target} ({n / target:.0%})")

    print("\nBy compulsory subject (target: {} each):".format(COMPULSORY_SUBJECTS_TARGET_EACH))
    by_subject = Counter(r.subject for r in records if r.category == "compulsory_subject")
    for subject, n in sorted(by_subject.items()):
        print(f"  {subject}: {n} / {COMPULSORY_SUBJECTS_TARGET_EACH}")

    print("\nDifficulty mix (target: easy 30% / medium 45% / hard 25%):")
    by_difficulty = Counter(r.difficulty for r in records)
    for diff, target_pct in DIFFICULTY_MIX_TARGET.items():
        n = by_difficulty.get(diff, 0)
        pct = n / total if total else 0
        print(f"  {diff}: {n} ({pct:.0%}, target {target_pct:.0%})")

    print("\nReview status (as the running app would actually serve it -- an expired time-sensitive")
    print("record counts as effectively draft, same downgrade question_service.seed_questions applies):")
    effective_status = [
        "draft" if (r.time_sensitive and is_expired(r.valid_as_of)) else r.review_status for r in records
    ]
    by_status = Counter(effective_status)
    for status in ("draft", "reviewed", "verified"):
        print(f"  {status}: {by_status.get(status, 0)}")

    if report.warnings:
        print(f"\n{len(report.warnings)} warning(s) (run app.rag.validate for full detail).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
