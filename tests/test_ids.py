import pytest

from openobjective.ids import assign_ids
from openobjective.validation import validate_objectives


def test_missing_ids_continue_after_the_highest_in_document_order():
    data = {
        "objectives": [
            {"title": "a", "children": [{"title": "b"}, {"id": "EX-7", "title": "c"}]},
            {"id": "EX-2", "title": "d", "children": [{"title": "e"}]},
        ]
    }

    assert assign_ids(data, "EX") == ["EX-8", "EX-9", "EX-10"]

    first, second = validate_objectives(data, "EX").value.objectives
    assert [first.id, *(child.id for child in first.children)] == ["EX-8", "EX-9", "EX-7"]
    assert [second.id, second.children[0].id] == ["EX-2", "EX-10"]


def test_first_id_is_one():
    assert assign_ids({"objectives": [{"title": "a"}]}, "EX") == ["EX-1"]


@pytest.mark.parametrize("blank", [None, ""])
def test_blank_id_counts_as_missing(blank):
    assert assign_ids({"objectives": [{"id": blank, "title": "a"}]}, "EX") == ["EX-1"]


def test_existing_ids_are_never_changed():
    data = {"objectives": [{"id": "EX-1"}, {"id": "EX-1"}, {"id": "wrong"}, {"id": 5}]}

    assert assign_ids(data, "EX") == []
    assert [node["id"] for node in data["objectives"]] == ["EX-1", "EX-1", "wrong", 5]


@pytest.mark.parametrize(
    "data",
    [None, [], {}, {"objectives": None}, {"objectives": "x"}, {"objectives": ["x", None]}],
)
def test_malformed_data_is_left_for_validation(data):
    assert assign_ids(data, "EX") == []


def test_objective_containing_itself_does_not_hang():
    node = {"title": "a"}
    node["children"] = [node]

    assert assign_ids({"objectives": [node]}, "EX") == ["EX-1"]
