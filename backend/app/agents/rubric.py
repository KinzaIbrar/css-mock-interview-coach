"""Evaluation rubrics as data (specs/agent.md §5): data/domains/<domain>/rubric.json.

Dimension ids, labels, descriptions, prompt guidance, improvement tips and heuristic-fallback signal
names all live in that file. Evaluation (prompts/evaluation.py), the dev heuristic (services/dev_evaluator.py)
and reporting (services/report_service.py, services/dashboard_service.py) read dimensions from here instead
of hardcoding them, so adding a rubric or renaming a dimension's label needs no code change - only the data
file (plus, for a brand-new rubric, a matching LLM response schema in agents/schemas.py; see
evaluation_agent.SCHEMA_BY_RUBRIC). Nothing here is cached across calls: this is a small JSON file read on
every lookup, which keeps tests (which may monkeypatch `settings.rubric_path`) and the dataset validator CLI
free of stale-cache surprises.
"""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.config import settings


class RubricError(Exception):
    """The rubric file is missing, malformed, or internally inconsistent."""

    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


class ScoreBand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    min: float
    max: float
    label: str


class RubricDimension(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    label: str
    description: str  # short, for the UI
    prompt_guidance: str  # longer, for the evaluator LLM's system prompt
    tip: str  # one-line improvement suggestion, shown when this dimension is a candidate's weakest
    heuristic_signal: str  # a key into app.services.dev_evaluator.SIGNALS


class Rubric(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    label: str
    applies_to_categories: list[str]
    bands: list[ScoreBand]
    dimensions: list[RubricDimension]

    @property
    def dimension_ids(self) -> list[str]:
        return [d.id for d in self.dimensions]


class RubricFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domain: str
    rubrics: list[Rubric]

    @field_validator("rubrics")
    @classmethod
    def _unique_rubric_and_dimension_ids(cls, v: list[Rubric]) -> list[Rubric]:
        ids = [r.id for r in v]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate rubric id in {ids}")
        for r in v:
            dim_ids = r.dimension_ids
            if len(dim_ids) != len(set(dim_ids)):
                raise ValueError(f"rubric '{r.id}' has duplicate dimension ids: {dim_ids}")
        return v


def load_rubrics(path: Path | None = None) -> RubricFile:
    """Load and validate the rubric file. Raises RubricError with readable messages on any problem -
    this is configuration data, not LLM output, so a problem here should fail loudly, not fall back."""
    p = path or settings.rubric_path
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RubricError([f"rubric file not found: {p}"]) from None
    except json.JSONDecodeError as exc:
        raise RubricError([f"rubric file is not valid JSON: {exc}"]) from None
    try:
        return RubricFile.model_validate(raw)
    except Exception as exc:  # noqa: BLE001 - surface pydantic's message, don't swallow it
        raise RubricError([str(exc)]) from exc


def get_rubric(rubric_id: str, *, path: Path | None = None) -> Rubric:
    file = load_rubrics(path)
    for r in file.rubrics:
        if r.id == rubric_id:
            return r
    raise RubricError([f"no rubric with id '{rubric_id}' in {path or settings.rubric_path}"])


def rubric_for_category(category: str, *, path: Path | None = None) -> Rubric:
    """The rubric whose `applies_to_categories` names this dataset category. Raises if none or more than
    one does - a category must be scored under exactly one rubric."""
    file = load_rubrics(path)
    matches = [r for r in file.rubrics if category in r.applies_to_categories]
    if not matches:
        raise RubricError([f"no rubric declares category '{category}' in applies_to_categories"])
    if len(matches) > 1:
        raise RubricError([f"category '{category}' is claimed by more than one rubric: {[r.id for r in matches]}"])
    return matches[0]


def dimension_meta_for_ids(ids, *, path: Path | None = None) -> dict[str, dict[str, str]]:
    """{dimension_id: {"label": ..., "description": ...}} for whichever of the given ids are known,
    searching every rubric in the file. Unknown ids are simply omitted (never fabricated)."""
    file = load_rubrics(path)
    by_id: dict[str, RubricDimension] = {}
    for r in file.rubrics:
        for d in r.dimensions:
            by_id[d.id] = d
    return {i: {"label": by_id[i].label, "description": by_id[i].description} for i in ids if i in by_id}
