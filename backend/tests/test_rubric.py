"""Rubric as data (specs/agent.md §5): data/domains/css/rubric.json is validated config, not LLM
output, so a problem here should fail loudly (RubricError), never silently fall back."""

import json

import pytest

from app.agents.evaluation_agent import SCHEMA_BY_RUBRIC
from app.agents.rubric import RubricError, dimension_meta_for_ids, get_rubric, load_rubrics, rubric_for_category
from app.core.constants import CATEGORIES, CRITERIA
from app.services.dev_evaluator import SIGNALS


def test_the_committed_rubric_file_is_valid():
    file = load_rubrics()
    assert file.domain == "css"
    assert {r.id for r in file.rubrics} == {"css_subject_v1", "css_viva_v1"}


def test_every_dataset_category_maps_to_exactly_one_rubric():
    for category in CATEGORIES:
        rubric = rubric_for_category(category)
        assert category in rubric.applies_to_categories


def test_subject_rubric_dimensions_match_the_css_criteria_constant():
    assert get_rubric("css_subject_v1").dimension_ids == CRITERIA


@pytest.mark.parametrize("rubric_id", list(SCHEMA_BY_RUBRIC))
def test_schema_fields_match_rubric_dimensions(rubric_id):
    """Every rubric wired to a Gemini response schema (evaluation_agent.SCHEMA_BY_RUBRIC) must have a
    schema whose fields are exactly that rubric's dimension ids - otherwise evaluation_agent._from_llm's
    `getattr(out, dim_id)` would raise AttributeError instead of falling back cleanly."""
    rubric = get_rubric(rubric_id)
    schema = SCHEMA_BY_RUBRIC[rubric_id]
    assert set(rubric.dimension_ids) <= set(schema.model_fields)


def test_every_heuristic_signal_named_in_the_rubric_is_known_to_dev_evaluator():
    """A typo'd `heuristic_signal` in rubric.json would silently fall back to the lowest-ceiling
    generic signal (see dev_evaluator.SIGNALS.get(..., SIGNALS["baseline_length"])) rather than crash -
    this test is what actually catches the typo."""
    file = load_rubrics()
    for rubric in file.rubrics:
        for dim in rubric.dimensions:
            assert dim.heuristic_signal in SIGNALS, f"{rubric.id}.{dim.id} names unknown signal {dim.heuristic_signal!r}"


def test_rubric_for_unknown_category_raises_not_silently_defaults():
    with pytest.raises(RubricError):
        rubric_for_category("not_a_real_category")


def test_get_rubric_for_unknown_id_raises():
    with pytest.raises(RubricError):
        get_rubric("not_a_real_rubric")


def test_load_rubrics_rejects_malformed_json(tmp_path):
    bad = tmp_path / "rubric.json"
    bad.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(RubricError):
        load_rubrics(bad)


def test_load_rubrics_rejects_a_rubric_missing_a_required_field(tmp_path):
    bad = tmp_path / "rubric.json"
    bad.write_text(json.dumps({"domain": "css", "rubrics": [{"id": "x", "label": "X", "applies_to_categories": [], "bands": [], "dimensions": [{"id": "a", "label": "A"}]}]}), encoding="utf-8")
    with pytest.raises(RubricError):
        load_rubrics(bad)


def test_load_rubrics_rejects_duplicate_dimension_ids(tmp_path):
    bad = tmp_path / "rubric.json"
    dim = {"id": "a", "label": "A", "description": "d", "prompt_guidance": "g", "tip": "t", "heuristic_signal": "baseline_length"}
    bad.write_text(json.dumps({
        "domain": "css",
        "rubrics": [{"id": "x", "label": "X", "applies_to_categories": [], "bands": [], "dimensions": [dim, dim]}],
    }), encoding="utf-8")
    with pytest.raises(RubricError):
        load_rubrics(bad)


def test_dimension_meta_for_ids_omits_unknown_ids_never_fabricates():
    meta = dimension_meta_for_ids(["constitutional_understanding", "not_a_real_dimension"])
    assert set(meta) == {"constitutional_understanding"}
    assert meta["constitutional_understanding"]["label"] == "Constitutional Understanding"
