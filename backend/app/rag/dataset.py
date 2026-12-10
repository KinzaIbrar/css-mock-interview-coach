"""Curated question dataset: record schema, validation and loading.

The dataset lives in `data/domains/css/questions/*.json` (one file per subject) as
`{"meta": {...}, "questions": [ {...}, ... ]}`. Validation is strict so that mistakes in hand-written
content (typos in field names, duplicate ids, empty answers, invalid subjects) fail loudly at load time.

Dataset field -> database column: id->source_id, question->text, expected_answer->reference_answer,
important_concepts->keywords. The other fields keep their names.

Schema v2 (specs/dataset.md §3) adds domain/category/syllabus_ref/follow_up_seeds/source_refs/
time_sensitive/valid_as_of/review_status/reviewed_by/reviewed_on/generated_with_ai to the v1 record.
Every v1 field is unchanged; a v1 file is not auto-upgraded by this module -- it must be migrated once
(see `backend/scripts/migrate_dataset_v2.py`) so `review_status`, `category` etc. are real, reviewed values
rather than guessed defaults every time the file is loaded.

`ai_checked_on`/`ai_check_notes` (optional, additive) record an AI fact-check pass -- an assistant
checking a draft record's claims against sources it actually opened and fixing what needed fixing.
This is independent of `review_status`/`reviewed_by`/`reviewed_on`, which stay a human sign-off: an
AI-checked record can, and typically still does, stay `review_status="draft"`.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from app.core.constants import (
    CATEGORIES,
    DOMAINS,
    QUESTION_DIFFICULTIES,
    REVIEW_STATUSES,
    SUBJECT_RESTRICTED_CATEGORIES,
    SUBJECTS,
    SYLLABUS_REF_REQUIRED_CATEGORIES,
    TIME_SENSITIVE_EXPIRY_DAYS,
)

ID_PATTERN = re.compile(r"^[a-z][a-z0-9]{1,5}-\d{3}$")  # e.g. pa-001
NEAR_DUPLICATE_JACCARD = 0.85
MIN_QUESTIONS_PER_SUBJECT_DIFFICULTY = 2  # warning threshold only


class DatasetError(Exception):
    """Raised when the dataset fails validation; `errors` lists every problem found."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__(f"Question dataset is invalid ({len(errors)} problem(s)):\n- " + "\n- ".join(errors[:20]))


class SourceRef(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = ""
    publisher: str = ""
    url: str = ""
    page: str = ""
    accessed: str = ""


def is_expired(valid_as_of: str | None, today: date | None = None) -> bool:
    """True once a time-sensitive record's `valid_as_of` is more than ~6 months old."""
    if not valid_as_of:
        return False
    today = today or date.today()
    as_of = datetime.strptime(valid_as_of, "%Y-%m-%d").date()
    return (today - as_of).days > TIME_SENSITIVE_EXPIRY_DAYS


class QuestionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str
    # Schema v2 fields (specs/dataset.md §3). `domain`/`category` are declared before `subject` so
    # that `subject`'s validator -- which needs to know `category` -- can see it via `info.data`
    # (pydantic validates fields in declaration order): this keeps the subject/category check a
    # FIELD-level validator, so it is still reported even when another field on the same record is
    # also invalid (a model-level `model_validator(mode="after")` only runs once every field already
    # validated cleanly, which would silently swallow this check whenever anything else is wrong).
    domain: str = "css"
    category: str
    question: str = Field(min_length=15)
    subject: str
    topic: str = Field(min_length=2)
    difficulty: str
    expected_answer: str = Field(min_length=40)
    important_concepts: list[str] = Field(min_length=3)
    evaluation_criteria: list[str] = Field(min_length=2)
    tags: list[str] = Field(min_length=1)
    explanation: str = Field(min_length=20)
    is_sample: bool = True

    syllabus_ref: str = ""
    follow_up_seeds: list[str] = Field(default_factory=list)
    source_refs: list[SourceRef] = Field(default_factory=list)
    time_sensitive: bool = False
    valid_as_of: str | None = None
    review_status: str = "draft"
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    generated_with_ai: bool = False

    # AI fact-check pass (distinct from human review_status): records that an AI assistant checked a
    # draft record's claims against sources it opened and fixed what needed fixing. This never advances
    # review_status on its own -- a human still has to set reviewed/verified.
    ai_checked_on: str | None = None
    ai_check_notes: str = ""

    @field_validator("id")
    @classmethod
    def valid_id(cls, v: str) -> str:
        if not ID_PATTERN.match(v):
            raise ValueError("id must look like 'pa-001' (lowercase prefix, hyphen, 3 digits)")
        return v

    @field_validator("difficulty")
    @classmethod
    def valid_difficulty(cls, v: str) -> str:
        if v not in QUESTION_DIFFICULTIES:
            raise ValueError(f"difficulty must be one of {QUESTION_DIFFICULTIES}")
        return v

    @field_validator("expected_answer", "question", "explanation")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v

    @field_validator("important_concepts", "evaluation_criteria", "tags")
    @classmethod
    def clean_string_list(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v]
        if any(not s for s in cleaned):
            raise ValueError("entries must not be empty")
        if any("|" in s for s in cleaned):
            raise ValueError("entries must not contain '|' (reserved by the CSV review round-trip)")
        if len({s.lower() for s in cleaned}) != len(cleaned):
            raise ValueError("entries must be unique")
        return cleaned

    @field_validator("tags")
    @classmethod
    def lower_tags(cls, v: list[str]) -> list[str]:
        return [t.lower() for t in v]

    @field_validator("follow_up_seeds")
    @classmethod
    def clean_follow_up_seeds(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v]
        if any(not s for s in cleaned):
            raise ValueError("follow_up_seeds entries must not be empty")
        if any("|" in s for s in cleaned):
            raise ValueError("follow_up_seeds entries must not contain '|' (reserved by the CSV review round-trip)")
        if len({s.lower() for s in cleaned}) != len(cleaned):
            raise ValueError("follow_up_seeds entries must be unique")
        if len(cleaned) > 3:
            raise ValueError("follow_up_seeds must have at most 3 entries")
        return cleaned

    @field_validator("domain")
    @classmethod
    def valid_domain(cls, v: str) -> str:
        if v not in DOMAINS:
            raise ValueError(f"domain must be one of {DOMAINS}")
        return v

    @field_validator("category")
    @classmethod
    def valid_category(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        return v

    @field_validator("subject")
    @classmethod
    def valid_subject(cls, v: str, info) -> str:
        if not v.strip():
            raise ValueError("subject must not be blank")
        category = info.data.get("category")
        if category in SUBJECT_RESTRICTED_CATEGORIES and v not in SUBJECTS:
            raise ValueError(f"subject must be one of {SUBJECTS} for category {category!r}")
        return v

    @field_validator("review_status")
    @classmethod
    def valid_review_status(cls, v: str) -> str:
        if v not in REVIEW_STATUSES:
            raise ValueError(f"review_status must be one of {REVIEW_STATUSES}")
        return v

    @field_validator("valid_as_of", "ai_checked_on")
    @classmethod
    def valid_date_format(cls, v: str | None, info) -> str | None:
        if v is None:
            return v
        try:
            datetime.strptime(v, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"{info.field_name} must be an ISO date 'YYYY-MM-DD'") from exc
        return v

    @model_validator(mode="after")
    def cross_field_rules(self) -> "QuestionRecord":
        if self.category in SYLLABUS_REF_REQUIRED_CATEGORIES and not self.syllabus_ref.strip():
            raise ValueError(f"syllabus_ref is required for category {self.category!r}")
        if self.time_sensitive and not self.valid_as_of:
            raise ValueError("valid_as_of is required when time_sensitive is true")
        if self.review_status in ("reviewed", "verified"):
            if not self.reviewed_by:
                raise ValueError(f"reviewed_by is required when review_status is {self.review_status!r}")
            if not self.reviewed_on:
                raise ValueError(f"reviewed_on is required when review_status is {self.review_status!r}")
        if self.review_status == "verified" and not any(
            ref.title.strip() or ref.publisher.strip() or ref.url.strip() for ref in self.source_refs
        ):
            raise ValueError(
                "verified questions require at least one source_ref with a title, publisher or url"
            )
        return self


@dataclass
class ValidationReport:
    records: list[QuestionRecord] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _normalise(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", text.lower()).strip()


def _tokens(text: str) -> set[str]:
    return set(_normalise(text).split())


def validate_records(raw_items: list[dict]) -> ValidationReport:
    """Validate raw dicts. Never raises; collects every problem so they can be fixed in one pass."""
    report = ValidationReport()
    for pos, item in enumerate(raw_items):
        label = f"#{pos + 1} ({item.get('id', '?')})" if isinstance(item, dict) else f"#{pos + 1}"
        if not isinstance(item, dict):
            report.errors.append(f"{label}: record must be an object")
            continue
        try:
            report.records.append(QuestionRecord.model_validate(item))
        except ValidationError as exc:
            for err in exc.errors():
                loc = ".".join(str(p) for p in err["loc"]) or "record"
                report.errors.append(f"{label}: {loc}: {err['msg']}")

    seen_ids: dict[str, int] = {}
    for rec in report.records:
        seen_ids[rec.id] = seen_ids.get(rec.id, 0) + 1
    for qid, count in seen_ids.items():
        if count > 1:
            report.errors.append(f"duplicate id {qid!r} appears {count} times")

    token_sets = [(r, _tokens(r.question)) for r in report.records]
    for i, (a, ta) in enumerate(token_sets):
        for b, tb in token_sets[i + 1:]:
            if a.id == b.id:
                continue
            if _normalise(a.question) == _normalise(b.question):
                report.errors.append(f"duplicate question text: {a.id} and {b.id}")
                continue
            union = ta | tb
            if union and len(ta & tb) / len(union) >= NEAR_DUPLICATE_JACCARD:
                report.errors.append(f"near-duplicate question text: {a.id} and {b.id}")

    for subject in SUBJECTS:
        if not any(r.subject == subject for r in report.records):
            report.warnings.append(f"no questions for subject {subject!r}")
            continue
        for diff in QUESTION_DIFFICULTIES:
            n = sum(1 for r in report.records if r.subject == subject and r.difficulty == diff)
            if n < MIN_QUESTIONS_PER_SUBJECT_DIFFICULTY:
                report.warnings.append(f"{subject} / {diff}: only {n} question(s)")

    for rec in report.records:
        if rec.time_sensitive and is_expired(rec.valid_as_of):
            report.warnings.append(
                f"{rec.id}: time_sensitive and valid_as_of={rec.valid_as_of} is more than "
                f"{TIME_SENSITIVE_EXPIRY_DAYS} days old -- needs re-review (treated as draft at seed time)"
            )
    return report


def read_raw_items(path: Path) -> list[dict]:
    """Read `questions` arrays from one JSON file, or from every *.json file in a directory."""
    files = sorted(path.glob("*.json")) if path.is_dir() else [path]
    if not files or not all(f.exists() for f in files):
        raise DatasetError([f"dataset not found at {path}"])
    items: list[dict] = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise DatasetError([f"{f.name}: invalid JSON ({exc})"]) from exc
        if not isinstance(data, dict) or not isinstance(data.get("questions"), list):
            raise DatasetError([f"{f.name}: expected an object with a 'questions' list"])
        items.extend(data["questions"])
    return items


def load_dataset(path: Path) -> list[QuestionRecord]:
    """Load and validate; raises DatasetError listing every problem if invalid."""
    report = validate_records(read_raw_items(path))
    if not report.ok:
        raise DatasetError(report.errors)
    return report.records
