import pytest

from openobjective.rollup import Totals, calculate_totals
from openobjective.validation import validate_objectives


def leaf(number, estimated=0, spent=0, completed=False):
    return {
        "id": f"EX-{number}",
        "title": "Leaf",
        "hours": {"estimated": estimated, "spent": spent},
        "completed": completed,
    }


def parent(number, *children):
    return {"id": f"EX-{number}", "title": "Parent", "children": list(children)}


def totals_of(*objectives):
    document = validate_objectives({"objectives": list(objectives)}, "EX").value
    return calculate_totals(document)


@pytest.mark.parametrize(
    ("objective", "expected"),
    [
        (leaf(1, 6, 2), Totals(6, 2, 4, leaves=1)),
        (leaf(1, 6, 2, True), Totals(6, 2, 0, leaves=1, completed_leaves=1)),
        (leaf(1, 6, 9), Totals(6, 9, 0, leaves=1)),
        (leaf(1, 0, 3), Totals(0, 3, 0, leaves=1, unestimated_leaves=1)),
        ({"id": "EX-1", "title": "Idea"}, Totals(leaves=1, unestimated_leaves=1)),
    ],
    ids=["open", "completed", "overspent", "unestimated", "only-title"],
)
def test_leaf(objective, expected):
    assert totals_of(objective).objectives == {"EX-1": expected}


def test_every_level_is_summed():
    result = totals_of(
        parent(
            1,
            parent(
                2,
                leaf(3, estimated=10, spent=4),
                leaf(4, estimated=5, spent=3, completed=True),
            ),
            parent(
                5,
                leaf(6, estimated=2, spent=6),  # overspent
                leaf(7, spent=1),  # no estimate
            ),
            leaf(8, estimated=1.5),
        ),
        leaf(9, estimated=8, spent=8, completed=True),
    )

    second = Totals(15, 7, 6, leaves=2, completed_leaves=1)
    fifth = Totals(2, 7, 0, leaves=2, unestimated_leaves=1)
    first = Totals(18.5, 14, 7.5, leaves=5, completed_leaves=1, unestimated_leaves=1)
    assert result.objectives["EX-2"] == second
    assert result.objectives["EX-5"] == fifth
    assert result.objectives["EX-1"] == first
    assert result.project == Totals(26.5, 22, 7.5, 6, 2, 1)
    assert set(result.objectives) == {f"EX-{number}" for number in range(1, 10)}


def test_parent_is_completed_when_all_leaves_below_it_are():
    done = parent(1, parent(2, leaf(3, completed=True)), leaf(4, completed=True))
    partly = parent(5, parent(6, leaf(7, completed=True)), leaf(8))
    result = totals_of(done, partly)

    completed = {key for key, totals in result.objectives.items() if totals.completed}
    assert completed == {"EX-1", "EX-2", "EX-3", "EX-4", "EX-6", "EX-7"}
    assert not result.project.completed


def test_project_without_objectives_is_empty_and_not_completed():
    result = totals_of()

    assert result.project == Totals()
    assert result.objectives == {}
    assert not result.project.completed
