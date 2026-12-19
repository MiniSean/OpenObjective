"""Decides what is in a report: numbers, colours, lists and sentences."""

from dataclasses import dataclass
from datetime import date
from enum import Enum, auto

from ..dependencies import work_order
from ..models import Objective, ObjectivesDocument, Schedule
from ..planning import Planning, make_planning
from ..rollup import ProjectTotals, Totals

COLORS = ("#1F6F78", "#C8553D", "#3D5A80", "#B07D12", "#7A5195", "#5B7F3A")
"""One per main objective, starting over when there are more."""
SIDE_COLOR = "#7B8388"


class Status(Enum):
    COMPLETED = auto()
    IN_PROGRESS = auto()
    TO_DO = auto()


@dataclass(frozen=True)
class Entry:
    """An objective with everything that a report shows about it."""

    objective: Objective
    number: str
    """Its place in the tree, such as 2.1.3. Only valid in this report."""
    above: tuple["Entry", ...]
    """The objectives above it, its root objective first."""
    is_first: bool
    is_last: bool
    """First or last of its parent. For a root: of the main or of the side objectives."""
    side: bool
    """True if it is, or belongs to, a side objective."""
    color: str
    totals: Totals

    @property
    def title(self) -> str:
        return self.objective.title

    @property
    def status(self) -> Status:
        if self.totals.completed:
            return Status.COMPLETED
        if self.totals.spent or self.totals.completed_leaves:
            return Status.IN_PROGRESS
        return Status.TO_DO


@dataclass(frozen=True)
class Report:
    title: str
    today: date
    summary: str
    entries: dict[str, Entry]
    """All objectives by id, in the order of the overview."""
    completed: list[Entry]
    open: list[Entry]
    """In the order in which they are worked on."""
    side: list[Entry]
    """Leaves of side objectives, completed ones first."""
    planning: Planning | None
    """None if the project has no schedule."""

    def needs(self, *entries: Entry) -> list[Entry]:
        """The objectives that one or more objectives depend on, in order."""
        needed = {i for entry in entries for i in entry.objective.depends_on}
        return [entry for i, entry in self.entries.items() if i in needed]


def make_report(
    title: str,
    document: ObjectivesDocument,
    totals: ProjectTotals,
    schedule: Schedule | None,
    today: date,
) -> Report:
    planning = make_planning(document, totals, schedule, today) if schedule else None
    entries = _entries(document, totals)
    leaves = [entry for entry in entries.values() if entry.objective.is_leaf]
    done = [entry for entry in leaves if entry.objective.completed]
    still_open = [entries[leaf.id] for leaf in work_order(document) if not leaf.completed]
    return Report(
        title,
        today,
        _summary(totals, planning),
        entries,
        [entry for entry in done if not entry.side],
        [entry for entry in still_open if not entry.side],
        [entry for entry in done + still_open if entry.side],
        planning,
    )


def _entries(document: ObjectivesDocument, totals: ProjectTotals) -> dict[str, Entry]:
    entries: dict[str, Entry] = {}

    def add(
        objectives: list[Objective], above: tuple[Entry, ...], count: int = 0
    ) -> None:
        for index, objective in enumerate(objectives):
            number = str(count + index + 1)
            if above:
                number = f"{above[-1].number}.{number}"
                color = above[0].color
            else:
                color = SIDE_COLOR if objective.side else COLORS[index % len(COLORS)]
            entry = Entry(
                objective,
                number,
                above,
                is_first=index == 0,
                is_last=index == len(objectives) - 1,
                side=above[0].side if above else objective.side,
                color=color,
                totals=totals.objectives[objective.id],
            )
            entries[objective.id] = entry
            add(objective.children, (*above, entry))

    main = [objective for objective in document.objectives if not objective.side]
    side = [objective for objective in document.objectives if objective.side]
    add(main, ())
    add(side, (), count=len(main))
    return entries


def _summary(totals: ProjectTotals, planning: Planning | None) -> str:
    project, side = totals.project, totals.side
    of_side = f", of which {side.remaining:g} h on side objectives" if side.leaves else ""
    sentences = [
        f"{project.completed_leaves} of {project.leaves} objectives completed.",
        f"{project.spent:g} h spent, {project.remaining:g} h left{of_side}.",
    ]
    if planning and planning.end:
        schedule = planning.calendar.schedule
        sentences.append(
            f"At {schedule.hours_per_week:g} h per week, the main objectives are "
            f"planned to end on {long_date(planning.end)}."
        )
        if schedule.target_end:
            needed = planning.needed_per_week
            effort = f"needs {needed:.0f} h per week" if needed else "is out of reach"
            sentences.append(
                f"The target end, {long_date(schedule.target_end)}, {effort}."
            )
    if project.unestimated_leaves:
        count = project.unestimated_leaves
        sentences.append(f"Not included: {count} without an estimate.")
    return " ".join(sentences)


def hours_text(entry: Entry) -> str:
    """The hours of a leaf in words."""
    totals = entry.totals
    if not totals.estimated:
        return f"{totals.spent:g} h spent, no estimate"
    if entry.status is Status.COMPLETED:
        return f"{totals.spent:g} h spent, {totals.estimated:g} h estimated"
    if not totals.remaining:
        return f"{totals.spent:g} h spent, estimate of {totals.estimated:g} h used up"
    return f"{totals.remaining:g} h left of {totals.estimated:g} h"


def when_text(entry: Entry, planning: Planning | None) -> str:
    """When a leaf is worked on. Empty if there is nothing to say about it."""
    if entry.status is Status.COMPLETED:
        return "completed"
    plan = planning.plans.get(entry.objective.id) if planning else None
    if not plan or not entry.totals.remaining:
        return "in progress" if entry.status is Status.IN_PROGRESS else ""
    if entry.status is Status.IN_PROGRESS:
        return f"in progress, planned until {long_date(plan.end)}"
    if plan.start == plan.end:
        return f"planned on {long_date(plan.end)}"
    return f"planned {plan.start.day} {plan.start:%B} to {long_date(plan.end)}"


def long_date(when: date) -> str:
    return f"{when.day} {when:%B %Y}"
