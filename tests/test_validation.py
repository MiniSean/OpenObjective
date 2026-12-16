import copy
from typing import get_args

import pytest

from openobjective.models import (
    Hours,
    Objective,
    ObjectivesDocument,
    Project,
    Settings,
)
from openobjective.validation import (
    InvalidDataError,
    validate_objectives,
    validate_project,
)

COMPLETE = {
    "objectives": [
        {
            "id": "parent",
            "title": "Publish the first release",
            "specific": "The engine can be used for daily tracking",
            "children": [
                {
                    "id": "leaf",
                    "title": "Test the storage layer",
                    "specific": "Loading and saving are tested",
                    "measurable": ["90% line coverage", "Passes on Windows"],
                    "achievable": "The module is small",
                    "relevant": "Data loss would make the tool useless",
                    "hours": {"estimated": 6, "spent": 2},
                    "completed": False,
                }
            ],
        }
    ]
}


@pytest.fixture
def document():
    return copy.deepcopy(COMPLETE)


@pytest.fixture
def parent(document):
    return document["objectives"][0]


@pytest.fixture
def leaf(parent):
    return parent["children"][0]


def errors_in(document):
    with pytest.raises(InvalidDataError) as error:
        validate_objectives(document)
    return [(p.objective, p.field) for p in error.value.problems]


def warnings_in(document):
    return [(p.objective, p.field) for p in validate_objectives(document).warnings]


def test_complete_document_has_no_problems(document):
    assert warnings_in(document) == []


def test_invalid_fields_are_reported_together(document, parent, leaf):
    parent["titel"] = "Unknown field"
    leaf["title"] = ""
    leaf["completed"] = "yes"
    leaf["hours"]["spent"] = -1

    assert sorted(errors_in(document)) == [
        ("leaf", "completed"),
        ("leaf", "hours.spent"),
        ("leaf", "title"),
        ("parent", "titel"),
    ]


def test_duplicate_id_is_an_error(document, leaf):
    leaf["id"] = "parent"

    assert errors_in(document) == [("parent", "id")]


def test_parent_has_no_own_hours_or_completion(document, parent):
    parent["hours"] = {"estimated": 6}
    parent["completed"] = False

    assert errors_in(document) == [("parent", "hours"), ("parent", "completed")]


def test_unfinished_objectives_give_warnings(document, parent):
    del parent["specific"]
    parent["children"] = [{"id": "leaf", "title": "Idea", "relevant": None}]

    assert warnings_in(document) == [
        ("parent", "specific"),
        ("leaf", "specific"),
        ("leaf", "measurable"),
        ("leaf", "achievable"),
        ("leaf", "relevant"),
        ("leaf", "hours.estimated"),
    ]


def test_project_needs_a_name():
    with pytest.raises(InvalidDataError, match="name: Required field is missing"):
        validate_project({"description": "No name"})


def test_only_the_default_project_may_be_none():
    """Optional values spread type errors; extend this only with good reason."""
    optional = [
        (model.__name__, name)
        for model in (Hours, Objective, ObjectivesDocument, Project, Settings)
        for name, field in model.model_fields.items()
        if type(None) in get_args(field.annotation)
    ]

    assert optional == [("Settings", "default_project")]


def test_schema_tells_authors_what_to_write():
    definitions = ObjectivesDocument.model_json_schema()["$defs"]

    assert definitions["Objective"]["required"] == ["title"]  # Not the id.
    for definition in definitions.values():
        assert all("description" in field for field in definition["properties"].values())


# Bugs found before


def test_position_of_an_invalid_target_counts_from_one(document, leaf):
    leaf["measurable"][1] = ""

    assert errors_in(document) == [("leaf", "measurable.2")]
