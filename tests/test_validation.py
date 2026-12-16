import copy
from typing import get_args

import pytest

from openobjective.models import Hours, Objective, ObjectivesDocument, Project, Settings
from openobjective import validation
from openobjective.validation import (
    InvalidDataError,
    validate_project,
    validate_settings,
)

# The example from docs/implementation-plan.md.
EXAMPLE = {
    "objectives": [
        {
            "id": "EX-1",
            "title": "Publish the first release",
            "specific": "The engine can be installed and used for daily tracking",
            "relevant": "Replaces scattered notes",
            "children": [
                {
                    "id": "EX-2",
                    "title": "Cover the storage layer with tests",
                    "specific": "Loading, saving and editing are tested",
                    "measurable": [
                        "At least 90% line coverage of the storage module",
                        "All tests pass on Windows and Linux",
                    ],
                    "achievable": "The module is small and has no external services",
                    "relevant": "Data loss would make the tool useless",
                    "hours": {"estimated": 6, "spent": 2},
                    "completed": False,
                }
            ],
        }
    ]
}


def validate_objectives(data):
    return validation.validate_objectives(data, "EX")


@pytest.fixture
def document():
    return copy.deepcopy(EXAMPLE)


@pytest.fixture
def parent(document):
    return document["objectives"][0]


@pytest.fixture
def leaf(parent):
    return parent["children"][0]


def found(problems):
    return [(p.objective, p.field) for p in problems]


def problems_in(data, validate=validate_objectives):
    with pytest.raises(InvalidDataError) as error:
        validate(data)
    return error.value.problems


def test_example_is_accepted(document):
    result = validate_objectives(document)

    assert result.warnings == ()
    root = result.value.objectives[0]
    assert not root.is_leaf
    assert root.children[0].is_leaf
    assert root.children[0].hours.spent == 2


@pytest.mark.parametrize("data", [{}, {"objectives": None}, {"objectives": []}])
def test_document_may_have_no_objectives(data):
    assert validate_objectives(data).value.objectives == []


# Errors


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("titel", "Unknown field"),
        ("id", "ex-2"),
        ("id", "EX-0"),
        ("id", "2"),
        ("title", "   "),
        ("title", 2026),
        ("measurable", "Not a list"),
        ("completed", "yes"),
    ],
)
def test_invalid_field_is_an_error(document, leaf, field, value):
    leaf[field] = value

    assert found(problems_in(document)) == [(leaf["id"], field)]


@pytest.mark.parametrize("field", ["estimated", "spent"])
@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), "6"])
def test_invalid_hours_are_an_error(document, leaf, field, value):
    leaf["hours"][field] = value

    assert found(problems_in(document)) == [("EX-2", f"hours.{field}")]


def test_unknown_field_in_hours_is_an_error(document, leaf):
    leaf["hours"]["planned"] = 3

    assert found(problems_in(document)) == [("EX-2", "hours.planned")]


def test_blank_target_is_an_error_naming_its_position(document, leaf):
    leaf["measurable"][1] = " "

    assert found(problems_in(document)) == [("EX-2", "measurable.2")]


def test_missing_title_is_an_error(document, leaf):
    del leaf["title"]

    assert found(problems_in(document)) == [("EX-2", "title")]


def test_objective_without_id_is_named_by_title_or_position(document, leaf):
    del leaf["id"]
    assert found(problems_in(document)) == [(leaf["title"], "id")]

    del leaf["title"]
    name = "objective at position 1.1"
    assert found(problems_in(document)) == [(name, "id"), (name, "title")]


def test_id_of_another_project_is_an_error(document, leaf):
    leaf["id"] = "EXTRA-2"

    assert found(problems_in(document)) == [("EXTRA-2", "id")]


def test_duplicate_id_is_an_error(document, leaf):
    leaf["id"] = "EX-1"
    problems = problems_in(document)

    assert found(problems) == [("EX-1", "id")]
    assert "Publish the first release" in problems[0].message


@pytest.mark.parametrize(
    ("field", "value"),
    [("hours", {"estimated": 6}), ("completed", True), ("completed", False)],
)
def test_leaf_only_field_on_parent_is_an_error(document, parent, field, value):
    parent[field] = value

    assert found(problems_in(document)) == [("EX-1", field)]


def test_all_invalid_fields_are_reported_together(document, parent, leaf):
    parent["title"] = ""
    leaf["hours"]["spent"] = -1

    assert found(problems_in(document)) == [
        ("EX-1", "title"),
        ("EX-2", "hours.spent"),
    ]


@pytest.mark.parametrize("data", [None, [], "text"])
def test_document_that_is_not_a_set_of_fields_is_an_error(data):
    assert found(problems_in(data)) == [("", "")]


def test_unknown_field_without_value_is_an_error(document, leaf):
    leaf["titel"] = None

    assert found(problems_in(document)) == [("EX-2", "titel")]


def test_errors_are_reported_together_with_warnings(document, parent, leaf):
    parent["completed"] = True
    del leaf["relevant"]

    assert found(problems_in(document)) == [("EX-1", "completed"), ("EX-2", "relevant")]


# Warnings


@pytest.mark.parametrize("field", ["specific", "measurable", "achievable", "relevant"])
@pytest.mark.parametrize("how", ["absent", "empty"])
def test_missing_smart_field_on_leaf_is_a_warning(document, leaf, field, how):
    if how == "absent":
        del leaf[field]
    else:
        leaf[field] = None

    assert found(validate_objectives(document).warnings) == [("EX-2", field)]


@pytest.mark.parametrize("hours", [None, {}, {"spent": 1}, {"estimated": 0}])
def test_missing_estimate_on_leaf_is_a_warning(document, leaf, hours):
    leaf["hours"] = hours

    assert found(validate_objectives(document).warnings) == [("EX-2", "hours.estimated")]


def test_parent_only_needs_its_own_specific_description(document, parent):
    del parent["specific"]
    del parent["relevant"]

    assert found(validate_objectives(document).warnings) == [("EX-1", "specific")]


def test_new_root_can_be_filled_in_later():
    result = validate_objectives({"objectives": [{"id": "EX-1", "title": "Idea"}]})

    assert len(result.warnings) == 5


# Reporting


def test_location_points_to_the_problem_in_the_document(document, leaf):
    leaf["hours"]["spent"] = -1
    broken = problems_in(document)[0]
    leaf["hours"] = None
    unfinished = validate_objectives(document).warnings[0]

    path = ("objectives", 0, "children", 0, "hours")
    assert broken.location == (*path, "spent")
    assert unfinished.location == (*path, "estimated")


def test_problem_reads_as_one_line(document, leaf):
    leaf["titel"] = "Typo"

    assert str(problems_in(document)[0]) == "error: EX-2, titel: Unknown field"


# Project configuration and settings


def test_project_is_accepted():
    data = {"name": "Example", "description": "Shows the format", "id_prefix": "EX"}

    assert validate_project(data).value.id_prefix == "EX"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"name": ""}, "name"),
        ({"id_prefix": "ex"}, "id_prefix"),
        ({"id_prefix": "EX-"}, "id_prefix"),
        ({"deadline": "2027"}, "deadline"),
    ],
)
def test_invalid_project_is_an_error(change, field):
    data = {"name": "Example", "id_prefix": "EX"} | change

    assert found(problems_in(data, validate_project)) == [("", field)]


def test_settings():
    assert validate_settings({}).value.default_project is None
    assert validate_settings({"default_project": "a"}).value.default_project == "a"
    assert found(problems_in({"project": "a"}, validate_settings)) == [("", "project")]


# Models


def test_only_the_default_project_may_be_none():
    """Guards against optional values creeping in; extend only with good reason."""
    models = (Hours, Objective, ObjectivesDocument, Project, Settings)
    optional = [
        (model.__name__, name)
        for model in models
        for name, field in model.model_fields.items()
        if type(None) in get_args(field.annotation)
    ]

    assert optional == [("Settings", "default_project")]


def test_schema_does_not_ask_authors_for_an_id():
    schema = ObjectivesDocument.model_json_schema()

    assert schema["$defs"]["Objective"]["required"] == ["title"]


def test_schema_describes_every_field():
    """Editors and LLMs rely on these descriptions."""
    for definition in ObjectivesDocument.model_json_schema()["$defs"].values():
        for name, field in definition["properties"].items():
            assert field.get("description"), name
