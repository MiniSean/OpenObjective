from openobjective.rollup import Totals, calculate_totals
from openobjective.validation import validate_objectives


def leaf(name, estimated=0, spent=0, completed=False):
    hours = {"estimated": estimated, "spent": spent}
    return {"id": name, "title": name, "hours": hours, "completed": completed}


def parent(name, *children):
    return {"id": name, "title": name, "children": list(children)}


def totals_of(*objectives):
    return calculate_totals(validate_objectives({"objectives": list(objectives)}).value)


def test_every_level_is_summed():
    result = totals_of(
        parent(
            "top",
            parent(
                "normal",
                leaf("open", estimated=10, spent=4),
                leaf("done", estimated=5, spent=3, completed=True),
            ),
            parent(
                "unusual",
                leaf("overspent", estimated=2, spent=6),
                leaf("unestimated", spent=1),
            ),
        ),
        leaf("other", estimated=1.5),
    )

    normal = Totals(15, 7, 6, leaves=2, completed_leaves=1)
    unusual = Totals(2, 7, 0, leaves=2, unestimated_leaves=1)
    top = Totals(17, 14, 6, leaves=4, completed_leaves=1, unestimated_leaves=1)
    assert result.objectives["normal"] == normal
    assert result.objectives["unusual"] == unusual
    assert result.objectives["top"] == top
    assert result.project == Totals(18.5, 14, 7.5, 5, 1, 1)


def test_parent_is_completed_when_all_leaves_below_it_are():
    result = totals_of(
        parent("all", parent("deeper", leaf("a", completed=True))),
        parent("some", leaf("b", completed=True), leaf("c")),
    )

    assert result.objectives["all"].completed
    assert not result.objectives["some"].completed


def test_empty_project_is_not_completed():
    assert totals_of().project == Totals()
    assert not totals_of().project.completed
