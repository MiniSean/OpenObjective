from openobjective.dependencies import leaf_needs, work_order
from openobjective.validation import validate_objectives


def objective(name, *children, **fields):
    return {"id": name, "title": name, "children": list(children), **fields}


def document(*objectives):
    return validate_objectives({"objectives": list(objectives)}).value


def test_dependencies_of_parents_hold_for_all_their_leaves():
    needs = leaf_needs(
        document(
            objective("first", objective("a"), objective("b")),
            objective("second", objective("c"), objective("d"), depends_on=["first"]),
            objective("e", depends_on=["d"]),
        )
    )

    assert needs == {
        "a": set(),
        "b": set(),
        "c": {"a", "b"},
        "d": {"a", "b"},
        "e": {"d"},
    }


def test_work_order():
    result = work_order(
        document(
            objective("side", objective("extra"), side=True),
            objective(
                "main",
                objective("waits", depends_on=["late"]),
                objective("done", completed=True),
                objective("new"),
            ),
            objective(
                "other",
                objective("late"),
                objective("busy", hours={"estimated": 4, "spent": 1}),
                objective("rest"),
            ),
        )
    )

    # Completed first, then work in progress. Its branch is continued before 'main'.
    expected = ["done", "busy", "late", "rest", "waits", "new", "extra"]
    assert [leaf.id for leaf in result] == expected
