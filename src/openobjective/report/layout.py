"""Decides where things go in a report. Knows nothing about the kind of file.

Sizes are fixed. What does not fit on a page continues on the next one.
"""

import math
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum, auto

from ..planning import DAYS_PER_WEEK, Planning
from .content import Entry, Report, Status

ROWS_PER_PAGE = 35
WEEKS_PER_PAGE = 20
DAYS_PER_PAGE = WEEKS_PER_PAGE * DAYS_PER_WEEK


# The branches next to the overview


class Arrival(Enum):
    """How a station is connected to what is above it."""

    ALONG = auto()
    """Straight down its own lane."""
    BRANCH = auto()
    """By a branch from the lane to the left."""
    START = auto()
    """By a branch from the trunk, which starts here."""
    DETACHED = auto()
    """Not at all."""


@dataclass(frozen=True)
class Branches:
    """The piece of the graph next to one line of the overview.

    Lane 0 is the trunk. The children of an objective are on the lane to the right of the
    one that it branches off from.
    """

    station: int
    """Lane of the station."""
    arrival: Arrival
    continues: bool
    """True if the lane of the station goes on below it."""
    passing: tuple[int, ...]
    """Other lanes that go on below this line."""


def branches_of(entry: Entry) -> Branches:
    path = (*entry.above, entry)
    depth = len(entry.above)
    passing = tuple(
        lane
        for lane, objective in enumerate(path)
        if not objective.is_last and not (lane == 0 and entry.side)
    )
    if entry.objective.is_leaf and depth:
        continues = depth in passing
        passing = tuple(lane for lane in passing if lane != depth)
        return Branches(depth, Arrival.ALONG, continues, passing)
    arrival = Arrival.BRANCH
    if not depth and entry.side:
        arrival = Arrival.DETACHED
    elif not depth and entry.is_first:
        arrival = Arrival.START
    return Branches(depth + 1, arrival, not entry.objective.is_leaf, passing)


# The pages of the planning


class Look(Enum):
    """The kinds of bars in the planning."""

    COMPLETED = auto()
    IN_PROGRESS = auto()
    TO_DO = auto()
    BRANCH = auto()


@dataclass(frozen=True)
class Bar:
    """A bar on one page, in working days from the left side of its calendar."""

    start: float
    end: float
    look: Look
    from_previous_page: bool
    on_next_page: bool


@dataclass(frozen=True)
class Row:
    entry: Entry
    bars: list[Bar]


@dataclass(frozen=True)
class Break:
    """A period without working hours, as far as it is on the page."""

    start: float
    end: float
    title: str


@dataclass(frozen=True)
class PlanningPage:
    mondays: list[date]
    """The first day of every week on the page."""
    rows: list[Row]
    breaks: list[Break]
    today: float | None
    target_end: float | None
    """Places of the vertical lines. None if not on this page."""

    @property
    def last_day(self) -> date:
        return self.mondays[-1] + timedelta(days=DAYS_PER_WEEK - 1)


def planning_pages(report: Report) -> list[PlanningPage]:
    """Divide the planning over pages: first in weeks, then in objectives."""
    planning = report.planning
    if not planning or not planning.plans:
        return []
    last = max(s.end for plan in planning.plans.values() for s in plan.stretches)
    sheets = math.floor(last / DAYS_PER_PAGE) + 1
    pages = [
        _page(planning, entries, sheet * DAYS_PER_PAGE)
        for entries in _divided(list(report.entries.values()))
        for sheet in range(sheets)
    ]
    return [page for page in pages if any(_shows_work(row) for row in page.rows)]


def _divided(entries: list[Entry]) -> list[list[Entry]]:
    """Divide objectives over pages, keeping a parent together with its first child."""
    parts = []
    while entries:
        size = min(ROWS_PER_PAGE, len(entries))
        while size > 1 and not entries[size - 1].objective.is_leaf:
            size -= 1
        parts.append(entries[:size])
        entries = entries[size:]
    return parts


def _shows_work(row: Row) -> bool:
    return any(bar.look is not Look.BRANCH for bar in row.bars)


def _page(planning: Planning, entries: list[Entry], first: int) -> PlanningPage:
    calendar = planning.calendar
    target = calendar.schedule.target_end

    def place(day: int) -> float | None:
        return day - first if first <= day < first + DAYS_PER_PAGE else None

    breaks = []
    for period in calendar.schedule.periods:
        start = calendar.day(period.first_day) - first
        end = calendar.day(period.last_day + timedelta(days=1)) - first
        if not period.hours_per_week and start < DAYS_PER_PAGE and end > 0:
            start, end = max(start, 0), min(end, DAYS_PER_PAGE)
            breaks.append(Break(start, end, period.title))
    return PlanningPage(
        [calendar.date(first + week * DAYS_PER_WEEK) for week in range(WEEKS_PER_PAGE)],
        [Row(entry, _bars(planning, entry, first)) for entry in entries],
        breaks,
        place(calendar.day(planning.today)),
        place(calendar.day(target + timedelta(days=1))) if target else None,
    )


def _bars(planning: Planning, entry: Entry, first: int) -> list[Bar]:
    plan = planning.plans.get(entry.objective.id)
    if not plan:
        return []
    bars = [(s.start, s.end, _look(entry, s.spent)) for s in plan.stretches]
    if not entry.objective.is_leaf:
        start = min(start for start, _, _ in bars)
        end = max(end for _, end, _ in bars)
        bars = [(start, end, Look.BRANCH)]
    after = first + DAYS_PER_PAGE
    return [
        Bar(
            max(start, first) - first,
            min(end, after) - first,
            look,
            from_previous_page=start < first,
            on_next_page=end > after,
        )
        for start, end, look in bars
        if start < after and (end > first or start == end == first)
    ]


def _look(entry: Entry, spent: bool) -> Look:
    if spent:
        return Look.COMPLETED
    in_progress = entry.status is Status.IN_PROGRESS
    return Look.IN_PROGRESS if in_progress else Look.TO_DO
