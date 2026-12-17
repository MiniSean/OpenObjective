from datetime import date

from openobjective.planning import make_planning
from openobjective.rollup import calculate_totals
from openobjective.validation import validate_objectives, validate_schedule

MONDAY = date(2026, 3, 16)
SCHEDULE = {
    "start": date(2026, 3, 2),
    "hours_per_week": 10,
    "periods": [{"first_day": date(2026, 3, 18), "last_day": date(2026, 3, 20)}],
}


def leaf(name, estimated=0, spent=0, **fields):
    hours = {"estimated": estimated, "spent": spent}
    return {"id": name, "title": name, "hours": hours, **fields}


# The example in docs/report-plan.md.
PROTOTYPE = {
    "id": "prototype",
    "title": "Build the prototype",
    "children": [
        leaf("choose", 6, 6, completed=True),
        leaf("assemble", 8, 8, completed=True, depends_on=["choose"]),
        leaf("guide", 6, depends_on=["assemble"]),
    ],
}
BATTERY = {
    "id": "battery",
    "title": "Determine the battery life",
    "children": [
        leaf("setup", 4),
        leaf("measure", 8, depends_on=["assemble", "setup"]),
    ],
}


def planning_of(*objectives, today=MONDAY, **schedule):
    document = validate_objectives({"objectives": list(objectives)}).value
    return make_planning(
        document,
        calculate_totals(document),
        validate_schedule(SCHEDULE | schedule).value,
        today,
    )


def days(planning):
    """First and last day in March of every objective."""
    return {i: (plan.start.day, plan.end.day) for i, plan in planning.plans.items()}


def test_hours_become_dates():
    planning = planning_of(PROTOTYPE, BATTERY)

    assert days(planning) == {
        # 14 hours spent, spread over the 10 working days before the 16th.
        "prototype": (2, 23),
        "choose": (2, 6),
        "assemble": (6, 13),
        # 18 hours left, at 2 hours a day and none from the 18th to the 20th.
        "guide": (16, 23),
        "battery": (24, 31),
        "setup": (24, 25),
        "measure": (26, 31),
    }
    assert planning.end == date(2026, 3, 31)


def test_unusual_leaves():
    planning = planning_of(
        leaf("unestimated"),
        leaf("overspent", 2, 3),
        leaf("free", completed=True),
        leaf("extra", 2, side=True),
    )
    stretches = {
        name: [(s.start, s.end, s.spent) for s in plan.stretches]
        for name, plan in planning.plans.items()
    }

    assert stretches == {
        "overspent": [(0, 10, True)],
        "free": [(0, 0, True)],
        "extra": [(10, 11, False)],
    }
    assert planning.end is None  # Only a side objective has hours left.


def test_planning_before_the_start_begins_at_the_start():
    planning = planning_of(leaf("new", 2), today=date(2026, 2, 20))

    assert days(planning) == {"new": (2, 2)}


def test_hours_per_week_needed_for_the_target_end():
    def needed(day):
        target = date(2026, 3, day)
        return planning_of(PROTOTYPE, BATTERY, target_end=target).needed_per_week

    assert needed(31) == 10  # 18 hours in 9 days.
    assert needed(24) == 22.5  # 18 hours in 4 days.
    assert needed(15) == 0  # Too late.
