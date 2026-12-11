"""The CSS board panel as data (specs/agent.md §3): data/domains/css/panel.json.

A Chair plus two Members, each "owning" a slice of `app.core.constants.CATEGORIES` (and, for the one
category that is split by subject -- `compulsory_subject` -- a slice of `SUBJECTS` too). Greeting,
transition and closing text are fixed templates, never generated: board-panel mode must add zero LLM
calls for routing or persona lines (specs/agent.md §2-3). Nothing here is cached across calls, matching
`app.agents.rubric` so tests can monkeypatch `settings.panel_path` freely.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.core.config import settings
from app.core.constants import CATEGORIES, SUBJECT_RESTRICTED_CATEGORIES, SUBJECTS

# Short, human-readable label for a category, used to fill a transition template's {category_label}.
# Presentational only -- never used for routing or scoring (that stays in app.agents.rubric).
CATEGORY_LABELS: dict[str, str] = {
    "viva_personal": "your background and motivation",
    "viva_situational": "situational and ethical scenarios",
    "governance": "Governance and Constitutional Studies",
    "ir": "International Relations",
    "optional_subject": "your optional subject",
    # compulsory_subject has no single label: the question's own `subject` is used instead.
}


class PanelError(Exception):
    """The panel file is missing, malformed, or internally inconsistent."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


class OwnedCategory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: str
    subjects: list[str] | None = None  # only meaningful (and required) for "compulsory_subject"

    @field_validator("category")
    @classmethod
    def known_category(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of {CATEGORIES}")
        return v


class PanelMember(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    name: str
    role: str
    title: str
    owns: list[OwnedCategory]
    avatar: str
    greeting_template: str
    transition_template: str
    closing_template: str

    def category_labels(self) -> list[str]:
        return [o.category for o in self.owns]


class Panel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domain: str
    chair: PanelMember
    members: list[PanelMember]

    @property
    def all_members(self) -> list[PanelMember]:
        return [self.chair, *self.members]

    @model_validator(mode="after")
    def _full_category_coverage(self) -> "Panel":
        errors: list[str] = []
        people = self.all_members
        ids = [m.id for m in people]
        if len(ids) != len(set(ids)):
            errors.append(f"duplicate panel member id in {ids}")

        # Every category must be owned by exactly one person, except "compulsory_subject" which is
        # split by subject and may be claimed by more than one person.
        owners_by_category: dict[str, list[str]] = {c: [] for c in CATEGORIES}
        compulsory_subject_owners: list[tuple[str, list[str]]] = []  # (member id, subjects)
        for m in people:
            for o in m.owns:
                owners_by_category[o.category].append(m.id)
                if o.category == "compulsory_subject":
                    compulsory_subject_owners.append((m.id, o.subjects or []))
                elif o.subjects:
                    errors.append(f"member '{m.id}' sets subjects for non-split category '{o.category}'")

        for category in CATEGORIES:
            if category == "compulsory_subject":
                continue
            owners = owners_by_category[category]
            if len(owners) != 1:
                errors.append(f"category '{category}' must be owned by exactly one panel member, got {owners}")

        if "compulsory_subject" in SUBJECT_RESTRICTED_CATEGORIES:
            covered: list[str] = []
            for _member_id, subjects in compulsory_subject_owners:
                if not subjects:
                    errors.append("a 'compulsory_subject' owner must list 'subjects'")
                covered.extend(subjects)
            compulsory_subjects = [s for s in SUBJECTS if s not in _NON_COMPULSORY_SUBJECTS]
            if sorted(covered) != sorted(compulsory_subjects):
                errors.append(
                    f"'compulsory_subject' subjects must exactly cover {sorted(compulsory_subjects)} "
                    f"across all owners (no gaps/overlap); got {sorted(covered)}"
                )

        if errors:
            raise ValueError("; ".join(errors))
        return self


# SUBJECTS also contains the single free-standing subject for "governance" and "ir" (which are NOT
# split by subject); those two are excluded when computing which SUBJECTS values belong to
# "compulsory_subject" specifically.
_NON_COMPULSORY_SUBJECTS = {"International Relations", "Governance and Constitutional Studies"}


def load_panel(path: Path | None = None) -> Panel:
    """Load and validate the panel file. Raises PanelError with readable messages on any problem --
    this is configuration data, not LLM output, so a problem here should fail loudly, not fall back."""
    p = path or settings.panel_path
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PanelError([f"panel file not found: {p}"]) from None
    except json.JSONDecodeError as exc:
        raise PanelError([f"panel file is not valid JSON: {exc}"]) from None
    try:
        return Panel.model_validate(raw)
    except Exception as exc:  # noqa: BLE001 - surface pydantic's message, don't swallow it
        raise PanelError([str(exc)]) from exc


def member_for_category(category: str, subject: str | None = None, *, path: Path | None = None) -> PanelMember:
    """The panel member who owns this category (and, for 'compulsory_subject', this subject).
    Raises PanelError if zero or more than one member claims it -- a question must have exactly one asker."""
    panel = load_panel(path)
    matches: list[PanelMember] = []
    for m in panel.all_members:
        for o in m.owns:
            if o.category != category:
                continue
            if category == "compulsory_subject":
                if subject is not None and subject in (o.subjects or []):
                    matches.append(m)
            else:
                matches.append(m)
    if not matches:
        raise PanelError([f"no panel member owns category '{category}' (subject={subject!r})"])
    if len(matches) > 1:
        raise PanelError(
            [f"category '{category}' (subject={subject!r}) is claimed by more than one member: {[m.id for m in matches]}"]
        )
    return matches[0]
