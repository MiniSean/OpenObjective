import copy
from datetime import date
from typing import get_args

import pytest

from openobjective.models import (
    Hours,
    Objective,
    ObjectivesDocument,
    Period,
    Project,
    Schedule,
    Settings,
)
from openobjective.validation import (
    InvalidDataError,
    validate_objectives,
    validate_project,
    validate_schedule,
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


def test_only_a_root_objective_can_be_a_side_objective(document, parent, leaf):
    parent["side"] = leaf["side"] = True

    assert errors_in(document) == [("leaf", "side")]


@pytest.mark.parametrize("needed", ["unknown", "leaf", "parent"])
def test_dependency_on_nothing_or_on_its_own_branch_is_an_error(document, leaf, needed):
    leaf["depends_on"] = [needed]

    assert errors_in(document) == [("leaf", "depends_on")]


def test_circle_of_dependencies_through_a_parent_is_an_error(document, parent, leaf):
    other = leaf | {"id": "other"}
    document["objectives"].append(other)
    parent["depends_on"] = ["other"]
    validate_objectives(document)  # Not a circle yet.

    other["depends_on"] = ["leaf"]
    assert errors_in(document) == [("leaf", "depends_on")]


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


def test_schedule_needs_days_in_order():
    def wrong_fields(**fields):
        with pytest.raises(InvalidDataError) as error:
            validate_schedule({"start": date(2026, 3, 2), "hours_per_week": 10} | fields)
        return [problem.field for problem in error.value.problems]

    def period(first, last):
        return {"first_day": date(2026, 3, first), "last_day": date(2026, 3, last)}

    assert wrong_fields(start="2 March", hours_per_week=0) == ["start", "hours_per_week"]
    assert wrong_fields(target_end=date(2026, 3, 1)) == ["target_end"]
    assert wrong_fields(periods=[period(9, 6)]) == ["periods.1.last_day"]
    assert wrong_fields(periods=[period(9, 13), period(4, 9)]) == ["periods.1"]


def test_only_these_fields_may_be_none():
    """Optional values spread type errors; extend this only with good reason."""
    models = (Hours, Objective, ObjectivesDocument, Period, Project, Schedule, Settings)
    optional = [
        (model.__name__, name)
        for model in models
        for name, field in model.model_fields.items()
        if type(None) in get_args(field.annotation)
    ]

    assert optional == [("Schedule", "target_end"), ("Settings", "default_project")]


def test_schema_tells_authors_what_to_write():
    definitions = ObjectivesDocument.model_json_schema()["$defs"]

    assert definitions["Objective"]["required"] == ["title"]  # Not the id.
    for definition in definitions.values():
        assert all("description" in field for field in definition["properties"].values())


# Bugs found before


def test_position_of_an_invalid_target_counts_from_one(document, leaf):
    leaf["measurable"][1] = ""

    assert errors_in(document) == [("leaf", "measurable.2")]
