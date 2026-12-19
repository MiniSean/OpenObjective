from datetime import date
from io import BytesIO

from pypdf import PdfReader

from openobjective.report.content import Status, hours_text, make_report, when_text
from openobjective.report.layout import (
    Arrival,
    Bar,
    Branches,
    Break,
    Look,
    branches_of,
    planning_pages,
)
from openobjective.report.pdf import create_pdf
from openobjective.rollup import calculate_totals
from openobjective.validation import validate_objectives, validate_schedule


def objective(name, *children, estimated=0, spent=0, **fields):
    if children:
        return {"id": name, "title": name, "children": list(children), **fields}
    hours = {"estimated": estimated, "spent": spent}
    return {"id": name, "title": name, "hours": hours, **fields}


def report_of(*objectives, today=date(2026, 10, 1), **schedule):
    document = validate_objectives({"objectives": list(objectives)}).value
    return make_report(
        "Example",
        document,
        calculate_totals(document),
        validate_schedule(schedule).value if schedule else None,
        today,
    )


EXAMPLE = (
    objective(
        "extra",
        objective("idea", estimated=1),
        objective("tried", estimated=1, spent=1, completed=True),
        side=True,
    ),
    objective("single", estimated=2),
    objective(
        "big",
        objective(
            "part",
            objective("late", estimated=4, depends_on=["busy"]),
            objective("done", estimated=4, spent=5, completed=True),
        ),
        objective("busy", estimated=4, spent=1),
    ),
)


def test_numbers_and_lists():
    report = report_of(*EXAMPLE)

    def ids(entries):
        return [entry.objective.id for entry in entries]

    assert {i: entry.number for i, entry in report.entries.items()} == {
        "single": "1",
        "big": "2",
        "part": "2.1",
        "late": "2.1.1",
        "done": "2.1.2",
        "busy": "2.2",
        "extra": "3",
        "idea": "3.1",
        "tried": "3.2",
    }
    assert ids(report.completed) == ["done"]
    assert ids(report.open) == ["busy", "late", "single"]
    assert ids(report.side) == ["tried", "idea"]
    assert ids(report.needs(*report.entries.values())) == ["busy"]
    assert report.entries["part"].status is Status.IN_PROGRESS
    assert report.summary == (
        "2 of 6 objectives completed. "
        "7 h spent, 10 h left, of which 1 h on side objectives."
    )


def test_dates_in_words():
    schedule = {"start": date(2026, 10, 1), "hours_per_week": 10}
    report = report_of(*EXAMPLE, target_end=date(2026, 10, 30), **schedule)
    late, done = report.entries["late"], report.entries["done"]

    assert when_text(late, report.planning) == "planned 2 October to 6 October 2026"
    assert hours_text(late) == "4 h left of 4 h"
    assert when_text(done, report.planning) == "completed"
    assert report.summary.endswith(
        "At 10 h per week, the main objectives are planned to end on 7 October 2026. "
        "The target end, 30 October 2026, needs 2 h per week."
    )


def test_branches_next_to_the_overview():
    branches = {i: branches_of(e) for i, e in report_of(*EXAMPLE).entries.items()}

    assert branches == {
        "single": Branches(1, Arrival.START, False, (0,)),
        "big": Branches(1, Arrival.BRANCH, True, ()),
        "part": Branches(2, Arrival.BRANCH, True, (1,)),
        "late": Branches(2, Arrival.ALONG, True, (1,)),
        "done": Branches(2, Arrival.ALONG, False, (1,)),
        "busy": Branches(1, Arrival.ALONG, False, ()),
        "extra": Branches(1, Arrival.DETACHED, True, ()),
        "idea": Branches(1, Arrival.ALONG, True, ()),
        "tried": Branches(1, Arrival.ALONG, False, ()),
    }


def test_description_is_only_divided_if_longer_than_a_page():
    text = "A sentence that says what is made in this objective. "
    report = report_of(
        objective("first", specific=text * 250),
        *[objective(f"next{i}", specific=text * 30) for i in range(6)],
    )
    reader = PdfReader(BytesIO(create_pdf(report).data))
    _, start, *others = [page.extract_text() for page in reader.pages]

    assert "Open objectives" in start and text.strip() in start
    for page in others[1:]:
        assert page.count("Specific") == page.count("Relevant") > 0


def test_planning_continues_on_the_next_page():
    """Nine months of work, with 20 weeks on a page."""
    first, second = planning_pages(
        report_of(
            objective(
                "project",
                objective("short", estimated=60),
                objective("long", estimated=280),
                objective("end", estimated=360),
            ),
            start=date(2026, 9, 28),
            hours_per_week=20,
            periods=[
                {
                    "first_day": date(2027, 2, 8),
                    "last_day": date(2027, 2, 19),
                    "title": "Holiday",
                }
            ],
        )
    )

    assert (first.mondays[0], first.last_day) == (date(2026, 9, 28), date(2027, 2, 12))
    assert (second.mondays[0], second.last_day) == (date(2027, 2, 15), date(2027, 7, 2))
    assert [r.entry.title for r in first.rows] == [r.entry.title for r in second.rows]
    assert (first.today, second.today) == (3, None)
    assert first.breaks == [Break(95, 100, "Holiday")]
    assert second.breaks == [Break(0, 5, "Holiday")]

    # 360 hours are 90 days. Together with the 10 days of the holiday: from 88 to 188.
    assert first.rows[3].bars == [Bar(88, 100, Look.TO_DO, False, True)]
    assert second.rows[3].bars == [Bar(0, 88, Look.TO_DO, True, False)]
    assert second.rows[1].bars == []
