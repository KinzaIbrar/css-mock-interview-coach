"""One-off migration: data/questions/*.json (schema v1) -> data/domains/css/questions/*.json (schema v2).

Run manually, once:
    .venv\\Scripts\\python -m scripts.migrate_dataset_v2

Every existing field is copied unchanged (no content loss, no id changes). New v2 fields get a fixed,
explicit default per file (see MAPPING below) -- this is a mechanical, auditable migration, not a
per-question content-curation pass. Phase 2 plan §3 has the reasoning behind each mapping.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OLD_DIR = ROOT / "data" / "questions"
NEW_DIR = ROOT / "data" / "domains" / "css" / "questions"

# file name -> (category, syllabus_ref). `subject` and every other v1 field are left untouched.
MAPPING = {
    "pakistan_affairs.json": ("compulsory_subject", "FPSC CE-2016+ syllabus — Pakistan Affairs"),
    "current_affairs.json": ("compulsory_subject", "FPSC CE-2016+ syllabus — Current Affairs"),
    "islamic_studies.json": ("compulsory_subject", "FPSC CE-2016+ syllabus — Islamic Studies"),
    "english.json": (
        "compulsory_subject",
        "FPSC CE-2016+ syllabus — English Essay / English (Precis & Composition)",
    ),
    "general_knowledge.json": ("compulsory_subject", "FPSC CE-2016+ syllabus — General Science & Ability"),
    "governance_constitutional_studies.json": (
        "governance",
        "FPSC CE-2016+ syllabus — Pakistan Affairs §I / Constitution of Pakistan 1973",
    ),
    "international_relations.json": ("ir", "FPSC CE-2016+ syllabus — International Relations"),
}

V2_DEFAULTS = {
    "domain": "css",
    "follow_up_seeds": [],
    "source_refs": [],
    "time_sensitive": False,
    "valid_as_of": None,
    "review_status": "draft",
    "reviewed_by": None,
    "reviewed_on": None,
    "generated_with_ai": False,
}


def migrate_file(name: str) -> tuple[int, list[str]]:
    category, syllabus_ref = MAPPING[name]
    data = json.loads((OLD_DIR / name).read_text(encoding="utf-8"))
    ids = []
    for q in data["questions"]:
        q["category"] = category
        q["syllabus_ref"] = syllabus_ref
        for k, v in V2_DEFAULTS.items():
            q[k] = v
        ids.append(q["id"])
    NEW_DIR.mkdir(parents=True, exist_ok=True)
    (NEW_DIR / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(data["questions"]), ids


def main() -> None:
    total = 0
    all_ids: list[str] = []
    for name in MAPPING:
        if not (OLD_DIR / name).exists():
            print(f"skip (not found): {name}")
            continue
        count, ids = migrate_file(name)
        total += count
        all_ids.extend(ids)
        print(f"{name}: {count} question(s) -> {NEW_DIR / name}")
    assert len(all_ids) == len(set(all_ids)), "duplicate ids across migrated files"
    print(f"Total migrated: {total}")


if __name__ == "__main__":
    main()
