"""Calculates when each objective is worked on, from its hours and the schedule.

Time is counted in working days from the Monday of the week in which the project starts,
with five days in a week. So 7.5 is halfway the Wednesday of the second week. Weekends do
not exist in this count.
"""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from .dependencies import leaves_of, work_order
from .models import Objective, ObjectivesDocument, Schedule
from .rollup import ProjectTotals

DAYS_PER_WEEK = 5


class Calendar:
    """Converts between dates, working days and hours of work."""

    def __init__(self, schedule: Schedule) -> None:
        self.schedule = schedule
        self.first_monday = schedule.start - timedelta(days=schedule.start.weekday())

    def day(self, when: date) -> int:
        """Working days up to the start of a date. A weekend counts as the Monday."""
        weeks, weekday = divmod((when - self.first_monday).days, 7)
        return weeks * DAYS_PER_WEEK + min(weekday, DAYS_PER_WEEK)

    def date(self, day: int) -> date:
        weeks, weekday = divmod(day, DAYS_PER_WEEK)
        return self.first_monday + timedelta(days=weeks * 7 + weekday)

    def hours(self, day: int) -> float:
        """Hours of work planned on a working day."""
        when = self.date(day)
        for period in self.schedule.periods:
            if period.first_day <= when <= period.last_day:
                return period.hours_per_week / DAYS_PER_WEEK
        return self.schedule.hours_per_week / DAYS_PER_WEEK

    def hours_between(self, start: int, end: int) -> float:
        return sum(self.hours(day) for day in range(start, end))

    def work(self, start: float, hours: float) -> tuple[float, float]:
        """When work really starts and ends, if it can start at the given moment."""
        if hours <= 0:
            return start, start
        while not self.hours(math.floor(start)):
            start = math.floor(start) + 1
        now = start
        while True:
            day = math.floor(now)
            per_day = self.hours(day)
            if hours <= (day + 1 - now) * per_day + 1e-6:
                # Rounding keeps the end of a day from falling just behind it.
                return start, round(now + hours / per_day, 6)
            hours -= (day + 1 - now) * per_day
            now = day + 1


@dataclass(frozen=True)
class Stretch:
    """Time spent on one leaf without interruption by another one."""

    start: float
    end: float
    """Equal to the start if there are no hours to work."""
    spent: bool
    """True for hours already worked, False for hours left."""


@dataclass(frozen=True)
class Plan:
    """When one objective is worked on."""

    start: date
    end: date
    stretches: tuple[Stretch, ...]
    """For a parent, those of all leaves below it."""


@dataclass(frozen=True)
class Planning:
    """When everything in a project is worked on."""

    calendar: Calendar
    today: date
    order: list[Objective]
    """All leaves in the order in which they are worked on."""
    plans: dict[str, Plan]
    """By id. An open leaf without hours has none, and so has a parent of only those."""
    end: date | None
    """Last day of the main objectives. None if nothing is left to plan."""
    needed_per_week: float
    """Hours per week needed to reach the target end; 0 if there is none or if it is
    impossible."""


def make_planning(
    document: ObjectivesDocument,
    totals: ProjectTotals,
    schedule: Schedule,
    today: date,
) -> Planning:
    """Place the hours of all leaves one after the other.

    Hours left start today. Hours spent end today: how many there are is known, but not
    on which days, so they are spread over the time since the start.
    """
    calendar = Calendar(schedule)
    order = work_order(document)
    start = calendar.day(schedule.start)
    now = max(calendar.day(today), start)
    stretches: dict[str, list[Stretch]] = {leaf.id: [] for leaf in order}

    worked = [leaf for leaf in order if leaf.completed or leaf.hours.spent]
    available = calendar.hours_between(start, now)
    scale = available / totals.project.spent if available and totals.project.spent else 0
    moment: float = start if scale else now
    for leaf in worked:
        begin, moment = calendar.work(moment, leaf.hours.spent * scale)
        begin, moment = min(begin, now), min(moment, now)  # Rounding.
        stretches[leaf.id].append(Stretch(begin, moment, spent=True))

    moment = now
    for leaf in order:
        remaining = totals.objectives[leaf.id].remaining
        if remaining:
            begin, moment = calendar.work(moment, remaining)
            stretches[leaf.id].append(Stretch(begin, moment, spent=False))

    plans = {}
    for path in document.paths():
        found = [s for leaf in leaves_of(path[-1]) for s in stretches[leaf.id]]
        if found:
            plans[path[-1].id] = _plan(found, calendar)
    ends = [
        plans[root.id].end
        for root in document.objectives
        if root.id in plans and not root.side and totals.objectives[root.id].remaining
    ]
    return Planning(
        calendar,
        today,
        order,
        plans,
        max(ends, default=None),
        _needed_per_week(calendar, now, totals),
    )


def _plan(stretches: Iterable[Stretch], calendar: Calendar) -> Plan:
    found = tuple(stretches)
    start = math.floor(min(stretch.start for stretch in found))
    end = math.ceil(max(stretch.end for stretch in found)) - 1
    return Plan(calendar.date(start), calendar.date(max(start, end)), found)


def _needed_per_week(calendar: Calendar, now: int, totals: ProjectTotals) -> float:
    schedule = calendar.schedule
    if not schedule.target_end:
        return 0
    last = calendar.day(schedule.target_end + timedelta(days=1))
    available = calendar.hours_between(now, last)
    left = totals.project.remaining - totals.side.remaining
    return left / available * schedule.hours_per_week if available else 0
