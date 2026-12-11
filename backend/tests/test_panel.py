"""Board panel as data (specs/agent.md §3): data/domains/css/panel.json is validated config, not LLM
output, so a problem here should fail loudly (PanelError), never silently default."""

import json

import pytest

from app.agents.panel import PanelError, load_panel, member_for_category
from app.core.constants import CATEGORIES, SUBJECTS

_NON_COMPULSORY_SUBJECTS = {"International Relations", "Governance and Constitutional Studies"}


def test_the_committed_panel_file_is_valid():
    panel = load_panel()
    assert panel.domain == "css"
    assert panel.chair.role == "Chair"
    assert {m.id for m in panel.members} == {"member_a", "member_b"}


def test_every_dataset_category_resolves_to_exactly_one_member():
    for category in CATEGORIES:
        if category == "compulsory_subject":
            continue
        member = member_for_category(category)
        assert category in [o.category for o in member.owns]


def test_every_compulsory_subject_resolves_to_exactly_one_member():
    compulsory_subjects = [s for s in SUBJECTS if s not in _NON_COMPULSORY_SUBJECTS]
    assert compulsory_subjects  # sanity: there really are subject-split subjects
    seen_members = set()
    for subject in compulsory_subjects:
        member = member_for_category("compulsory_subject", subject)
        seen_members.add(member.id)
    assert len(seen_members) >= 1


def test_viva_categories_resolve_to_the_chair():
    panel = load_panel()
    assert member_for_category("viva_personal").id == panel.chair.id
    assert member_for_category("viva_situational").id == panel.chair.id


def test_member_for_unknown_category_raises_not_silently_defaults():
    with pytest.raises(PanelError):
        member_for_category("not_a_real_category")


def test_member_for_compulsory_subject_without_a_subject_raises():
    with pytest.raises(PanelError):
        member_for_category("compulsory_subject")


def test_member_for_compulsory_subject_with_unowned_subject_raises():
    with pytest.raises(PanelError):
        member_for_category("compulsory_subject", "Not A Real Subject")


def test_load_panel_rejects_malformed_json(tmp_path):
    bad = tmp_path / "panel.json"
    bad.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(PanelError):
        load_panel(bad)


def _base_member(id_, owns):
    return {
        "id": id_, "name": "N", "role": "Member", "title": "T", "owns": owns, "avatar": "a.png",
        "greeting_template": "g", "transition_template": "t", "closing_template": "c",
    }


def _file_without(missing_category: str) -> dict:
    """A full, valid panel file minus one category's ownership (for coverage-gap tests)."""
    owns_by_person = {
        "chair": [{"category": "viva_personal"}, {"category": "viva_situational"}],
        "member_a": [{"category": "ir"}, {"category": "compulsory_subject", "subjects": ["Pakistan Affairs", "Current Affairs", "English"]}],
        "member_b": [
            {"category": "governance"}, {"category": "optional_subject"},
            {"category": "compulsory_subject", "subjects": ["Islamic Studies", "General Knowledge"]},
        ],
    }
    for owns in owns_by_person.values():
        owns[:] = [o for o in owns if o["category"] != missing_category]
    return {
        "domain": "css",
        "chair": _base_member("chair", owns_by_person["chair"]),
        "members": [_base_member("member_a", owns_by_person["member_a"]), _base_member("member_b", owns_by_person["member_b"])],
    }


@pytest.mark.parametrize("category", CATEGORIES)
def test_load_panel_rejects_a_category_with_no_owner(tmp_path, category):
    bad = tmp_path / "panel.json"
    bad.write_text(json.dumps(_file_without(category)), encoding="utf-8")
    with pytest.raises(PanelError):
        load_panel(bad)


def test_load_panel_rejects_a_category_claimed_by_two_members(tmp_path):
    data = _file_without("ir")  # start from a file with a gap, then fill it twice
    data["chair"]["owns"].append({"category": "ir"})
    data["members"][0]["owns"].append({"category": "ir"})
    bad = tmp_path / "panel.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PanelError):
        load_panel(bad)


def test_load_panel_rejects_a_compulsory_subject_gap(tmp_path):
    data = _file_without("compulsory_subject")
    data["members"][0]["owns"].append({"category": "compulsory_subject", "subjects": ["Pakistan Affairs"]})
    bad = tmp_path / "panel.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PanelError):
        load_panel(bad)


def test_load_panel_rejects_a_compulsory_subject_overlap(tmp_path):
    data = _file_without("compulsory_subject")
    all_compulsory = [s for s in SUBJECTS if s not in _NON_COMPULSORY_SUBJECTS]
    data["members"][0]["owns"].append({"category": "compulsory_subject", "subjects": all_compulsory})
    data["members"][1]["owns"].append({"category": "compulsory_subject", "subjects": all_compulsory})
    bad = tmp_path / "panel.json"
    bad.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(PanelError):
        load_panel(bad)
